"""
Building Height Prediction - Training Pipeline
===============================================

Trains a LightGBM model to predict building heights from geometric and contextual features.

Features:
- Geometric: footprint area, perimeter, shape metrics
- Contextual: building type, neighborhood density
- Engineered: area/perimeter ratio, compactness, etc.

Model: LightGBM Regressor (gradient boosting)
Metric: RMSE, MAE, R²

Usage:
    python train_height_model.py --config config/ml_config.yaml
    python train_height_model.py --quick-test  # Small sample for testing
"""

import argparse
import json
import logging
import os
import pickle
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd
import psycopg2
from psycopg2 import extras
import lightgbm as lgb
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.preprocessing import LabelEncoder
import yaml


class BuildingHeightTrainer:
    """Training pipeline for building height prediction."""
    
    def __init__(self, config_path: str):
        """Initialize trainer with configuration."""
        self.config = self._load_config(config_path)
        self.logger = self._setup_logging()
        self.label_encoders = {}
        self.model = None
        self.feature_names = None
        self.metrics = {}
    
    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from YAML."""
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging."""
        log_dir = Path('logs')
        log_dir.mkdir(exist_ok=True)
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('logs/height_training.log'),
                logging.StreamHandler()
            ]
        )
        
        return logging.getLogger('HeightTrainer')
    
    def extract_training_data(self, limit: Optional[int] = None) -> pd.DataFrame:
        """
        Extract training data from PostGIS.
        
        Only includes buildings with known heights from OSM.
        
        Args:
            limit: Optional limit for quick testing.
            
        Returns:
            DataFrame with features and target.
        """
        self.logger.info("Extracting training data from database...")
        
        # Connect to database
        db_config = self.config['database']
        conn = psycopg2.connect(
            host=db_config['host'],
            port=db_config['port'],
            database=db_config['name'],
            user=db_config['user'],
            password=os.environ.get('POSTGRES_PASSWORD', db_config.get('password', ''))
        )
        
        # Query for buildings with known heights
        query = """
            WITH building_features AS (
                SELECT 
                    b.id,
                    b.height_meters as target_height,
                    b.building_type,
                    b.levels,
                    
                    -- Geometric features
                    ST_Area(b.geom::geography) as footprint_area_sqm,
                    ST_Perimeter(b.geom::geography) as perimeter_meters,
                    ST_NPoints(b.geom) as num_vertices,
                    
                    -- Shape metrics
                    -- Compactness: 4π × Area / Perimeter²
                    -- Perfect circle = 1.0, more irregular = lower
                    (4 * PI() * ST_Area(b.geom::geography)) / 
                        NULLIF(ST_Perimeter(b.geom::geography)^2, 0) as compactness,
                    
                    -- Elongation: Length/Width ratio
                    CASE 
                        WHEN ST_MinimumBoundingRadius(b.geom) IS NOT NULL THEN
                            ST_MaxDistance(b.geom, b.geom) / 
                            NULLIF(ST_MinimumBoundingRadius(b.geom) * 2, 0)
                        ELSE 1.0
                    END as elongation,
                    
                    -- Centroid coordinates (for spatial features)
                    ST_X(ST_Centroid(b.geom)) as centroid_lon,
                    ST_Y(ST_Centroid(b.geom)) as centroid_lat
                    
                FROM buildings b
                WHERE b.height_meters IS NOT NULL  -- Only buildings with known heights
                  AND b.height_meters > 0
                  AND b.height_meters < 300  -- Sanity check (tallest in Bengaluru ~160m)
            ),
            neighborhood_density AS (
                -- Calculate neighborhood building density
                SELECT 
                    bf.id,
                    COUNT(nb.id) as nearby_buildings_count,
                    AVG(nb.height_meters) as avg_nearby_height,
                    MAX(nb.height_meters) as max_nearby_height
                FROM building_features bf
                LEFT JOIN buildings nb 
                    ON ST_DWithin(
                        ST_Centroid(bf.geom)::geography,
                        ST_Centroid(nb.geom)::geography,
                        100  -- 100 meter radius
                    )
                    AND nb.id != bf.id
                    AND nb.height_meters IS NOT NULL
                GROUP BY bf.id
            )
            SELECT 
                bf.*,
                COALESCE(nd.nearby_buildings_count, 0) as nearby_buildings_count,
                COALESCE(nd.avg_nearby_height, 0) as avg_nearby_height,
                COALESCE(nd.max_nearby_height, 0) as max_nearby_height
            FROM building_features bf
            LEFT JOIN neighborhood_density nd ON bf.id = nd.id
            ORDER BY RANDOM()
        """
        
        if limit:
            query += f" LIMIT {limit}"
        
        df = pd.read_sql(query, conn)
        conn.close()
        
        self.logger.info(f"Extracted {len(df)} training samples")
        return df
    
    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Engineer additional features from raw data.
        
        Args:
            df: Raw feature DataFrame.
            
        Returns:
            DataFrame with engineered features.
        """
        self.logger.info("Engineering features...")
        
        df_eng = df.copy()
        
        # Area-to-perimeter ratio (indicates building size vs complexity)
        df_eng['area_perimeter_ratio'] = (
            df_eng['footprint_area_sqm'] / df_eng['perimeter_meters'].replace(0, np.nan)
        )
        
        # Square root of area (often more linear relationship with height)
        df_eng['sqrt_area'] = np.sqrt(df_eng['footprint_area_sqm'])
        
        # Log area (for skewed distributions)
        df_eng['log_area'] = np.log1p(df_eng['footprint_area_sqm'])
        
        # Estimated floors (if levels is available)
        if 'levels' in df_eng.columns:
            df_eng['has_levels'] = df_eng['levels'].notna().astype(int)
            df_eng['levels_filled'] = df_eng['levels'].fillna(0)
        
        # Building type encoding
        if 'building_type' in df_eng.columns:
            # Fill missing building types
            df_eng['building_type'] = df_eng['building_type'].fillna('unknown')
            
            # Label encode (will be handled as categorical by LightGBM)
            le = LabelEncoder()
            df_eng['building_type_encoded'] = le.fit_transform(df_eng['building_type'])
            self.label_encoders['building_type'] = le
        
        # Neighborhood density features
        df_eng['has_nearby_buildings'] = (df_eng['nearby_buildings_count'] > 0).astype(int)
        
        # Height ratio to neighborhood
        df_eng['height_vs_neighbors'] = (
            df_eng['target_height'] / df_eng['avg_nearby_height'].replace(0, np.nan)
        ).fillna(1.0)
        
        # Spatial features (coarse grid)
        df_eng['lat_bin'] = pd.cut(df_eng['centroid_lat'], bins=10, labels=False)
        df_eng['lon_bin'] = pd.cut(df_eng['centroid_lon'], bins=10, labels=False)
        
        self.logger.info(f"Engineered {len(df_eng.columns) - len(df.columns)} new features")
        
        return df_eng
    
    def prepare_data(
        self,
        df: pd.DataFrame,
        test_size: float = 0.2,
        val_size: float = 0.1
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Prepare train/val/test splits.
        
        Args:
            df: Full dataset.
            test_size: Test set proportion.
            val_size: Validation set proportion (from training set).
            
        Returns:
            Tuple of (train_df, val_df, test_df).
        """
        self.logger.info("Preparing train/val/test splits...")
        
        # First split: train+val vs test
        train_val_df, test_df = train_test_split(
            df,
            test_size=test_size,
            random_state=42,
            shuffle=True
        )
        
        # Second split: train vs val
        train_df, val_df = train_test_split(
            train_val_df,
            test_size=val_size / (1 - test_size),  # Adjust for already split data
            random_state=42,
            shuffle=True
        )
        
        self.logger.info(f"Train: {len(train_df)}, Val: {len(val_df)}, Test: {len(test_df)}")
        
        return train_df, val_df, test_df
    
    def train_model(
        self,
        train_df: pd.DataFrame,
        val_df: pd.DataFrame
    ) -> lgb.LGBMRegressor:
        """
        Train LightGBM model.
        
        Args:
            train_df: Training data.
            val_df: Validation data.
            
        Returns:
            Trained model.
        """
        self.logger.info("Training LightGBM model...")
        
        # Define feature columns
        feature_cols = [
            # Geometric
            'footprint_area_sqm',
            'perimeter_meters',
            'num_vertices',
            'compactness',
            'elongation',
            
            # Engineered geometric
            'area_perimeter_ratio',
            'sqrt_area',
            'log_area',
            
            # Building attributes
            'building_type_encoded',
            'levels_filled',
            'has_levels',
            
            # Neighborhood
            'nearby_buildings_count',
            'avg_nearby_height',
            'max_nearby_height',
            'has_nearby_buildings',
            
            # Spatial
            'lat_bin',
            'lon_bin'
        ]
        
        # Filter to available features
        feature_cols = [f for f in feature_cols if f in train_df.columns]
        self.feature_names = feature_cols
        
        X_train = train_df[feature_cols]
        y_train = train_df['target_height']
        
        X_val = val_df[feature_cols]
        y_val = val_df['target_height']
        
        # LightGBM parameters
        params = {
            'objective': 'regression',
            'metric': 'rmse',
            'boosting_type': 'gbdt',
            'num_leaves': 31,
            'learning_rate': 0.05,
            'feature_fraction': 0.9,
            'bagging_fraction': 0.8,
            'bagging_freq': 5,
            'verbose': -1,
            'min_data_in_leaf': 20,
            'max_depth': 8,
            'random_state': 42
        }
        
        # Train model with early stopping
        self.model = lgb.LGBMRegressor(**params, n_estimators=1000)
        
        self.model.fit(
            X_train, y_train,
            eval_set=[(X_val, y_val)],
            eval_metric='rmse',
            callbacks=[
                lgb.early_stopping(stopping_rounds=50, verbose=True),
                lgb.log_evaluation(period=100)
            ]
        )
        
        self.logger.info(f"Training complete. Best iteration: {self.model.best_iteration_}")
        
        return self.model
    
    def evaluate_model(
        self,
        model: lgb.LGBMRegressor,
        test_df: pd.DataFrame
    ) -> Dict:
        """
        Evaluate model performance.
        
        Args:
            model: Trained model.
            test_df: Test data.
            
        Returns:
            Dictionary of metrics.
        """
        self.logger.info("Evaluating model...")
        
        X_test = test_df[self.feature_names]
        y_test = test_df['target_height']
        
        # Predict
        y_pred = model.predict(X_test)
        
        # Calculate metrics
        metrics = {
            'rmse': np.sqrt(mean_squared_error(y_test, y_pred)),
            'mae': mean_absolute_error(y_test, y_pred),
            'r2': r2_score(y_test, y_pred),
            'mape': np.mean(np.abs((y_test - y_pred) / y_test)) * 100,
            'num_test_samples': len(y_test),
            'mean_true_height': float(y_test.mean()),
            'mean_pred_height': float(y_pred.mean())
        }
        
        self.metrics = metrics
        
        # Log metrics
        self.logger.info("=" * 60)
        self.logger.info("Model Performance Metrics")
        self.logger.info("=" * 60)
        self.logger.info(f"RMSE:  {metrics['rmse']:.2f} meters")
        self.logger.info(f"MAE:   {metrics['mae']:.2f} meters")
        self.logger.info(f"R²:    {metrics['r2']:.4f}")
        self.logger.info(f"MAPE:  {metrics['mape']:.2f}%")
        self.logger.info(f"Test samples: {metrics['num_test_samples']}")
        self.logger.info("=" * 60)
        
        # Feature importance
        feature_importance = pd.DataFrame({
            'feature': self.feature_names,
            'importance': model.feature_importances_
        }).sort_values('importance', ascending=False)
        
        self.logger.info("\nTop 10 Important Features:")
        for idx, row in feature_importance.head(10).iterrows():
            self.logger.info(f"  {row['feature']:30s} {row['importance']:>10.0f}")
        
        return metrics
    
    def save_model(self, output_dir: str = 'models'):
        """
        Save trained model and artifacts.
        
        Args:
            output_dir: Directory to save model.
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save model
        model_file = output_path / f'height_model_{timestamp}.pkl'
        with open(model_file, 'wb') as f:
            pickle.dump(self.model, f)
        
        # Save metadata
        metadata = {
            'timestamp': timestamp,
            'feature_names': self.feature_names,
            'label_encoders': {k: v.classes_.tolist() for k, v in self.label_encoders.items()},
            'metrics': self.metrics,
            'model_params': self.model.get_params()
        }
        
        metadata_file = output_path / f'height_model_{timestamp}_metadata.json'
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        # Save a "latest" symlink
        latest_model = output_path / 'height_model_latest.pkl'
        latest_metadata = output_path / 'height_model_latest_metadata.json'
        
        if latest_model.exists():
            latest_model.unlink()
        if latest_metadata.exists():
            latest_metadata.unlink()
        
        latest_model.symlink_to(model_file.name)
        latest_metadata.symlink_to(metadata_file.name)
        
        self.logger.info(f"Model saved to: {model_file}")
        self.logger.info(f"Metadata saved to: {metadata_file}")
    
    def run(self, quick_test: bool = False):
        """
        Run full training pipeline.
        
        Args:
            quick_test: If True, use small sample for quick testing.
        """
        self.logger.info("=" * 70)
        self.logger.info("Building Height Prediction - Training Pipeline")
        self.logger.info("=" * 70)
        
        # Extract data
        limit = 1000 if quick_test else None
        df = self.extract_training_data(limit=limit)
        
        # Engineer features
        df_eng = self.engineer_features(df)
        
        # Prepare splits
        train_df, val_df, test_df = self.prepare_data(df_eng)
        
        # Train model
        self.train_model(train_df, val_df)
        
        # Evaluate
        self.evaluate_model(self.model, test_df)
        
        # Save model
        self.save_model()
        
        self.logger.info("=" * 70)
        self.logger.info("Training pipeline complete!")
        self.logger.info("=" * 70)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Train Building Height Model')
    parser.add_argument('--config', '-c', default='config/shadow_pipeline.yaml',
                       help='Path to config YAML file')
    parser.add_argument('--quick-test', action='store_true',
                       help='Quick test with small sample')
    args = parser.parse_args()
    
    trainer = BuildingHeightTrainer(args.config)
    trainer.run(quick_test=args.quick_test)


if __name__ == '__main__':
    main()
