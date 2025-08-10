import os
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
import joblib

def train_model(processed_data_path, models_dir):
    """
    Loads processed data, trains a model, evaluates it, and saves the artifacts.

    :param processed_data_path: Path to the processed data CSV file.
    :param models_dir: Directory to save the model and scaler.
    """
    print(f"Loading processed data from {processed_data_path}...")
    df = pd.read_csv(processed_data_path)

    # --- Data Preparation ---
    # Define features (X) and target (y)
    # Exclude non-feature columns
    features_to_exclude = ['timestamp', 'datetime', 'target']
    X = df.drop(columns=features_to_exclude)
    y = df['target']

    # --- Chronological Data Split ---
    # 70% train, 15% validation, 15% test
    print("Splitting data chronologically...")
    train_size = int(0.7 * len(df))
    val_size = int(0.15 * len(df))

    X_train, y_train = X[:train_size], y[:train_size]
    X_val, y_val = X[train_size:train_size + val_size], y[train_size:train_size + val_size]
    X_test, y_test = X[train_size + val_size:], y[train_size + val_size:]

    print(f"Train set size: {len(X_train)}")
    print(f"Validation set size: {len(X_val)}")
    print(f"Test set size: {len(X_test)}")

    # --- Feature Scaling ---
    print("Scaling features...")
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_val_scaled = scaler.transform(X_val)
    X_test_scaled = scaler.transform(X_test) # We'll need this for backtesting

    # --- Model Training ---
    print("Training XGBoost model...")
    # Handle class imbalance
    scale_pos_weight = y_train.value_counts()[0] / y_train.value_counts()[1]

    model = xgb.XGBClassifier(
        objective='binary:logistic',
        eval_metric='logloss',
        use_label_encoder=False,
        scale_pos_weight=scale_pos_weight,
        random_state=42
    )

    model.fit(X_train_scaled, y_train)

    # --- Model Evaluation ---
    print("Evaluating model on the validation set...")
    y_pred_val = model.predict(X_val_scaled)

    accuracy = accuracy_score(y_val, y_pred_val)
    precision = precision_score(y_val, y_pred_val)
    recall = recall_score(y_val, y_pred_val)
    f1 = f1_score(y_val, y_pred_val)

    print(f"Validation Accuracy: {accuracy:.4f}")
    print(f"Validation Precision: {precision:.4f}")
    print(f"Validation Recall: {recall:.4f}")
    print(f"Validation F1-Score: {f1:.4f}")

    # --- Save Artifacts ---
    print("Saving model and scaler...")
    os.makedirs(models_dir, exist_ok=True)
    joblib.dump(model, os.path.join(models_dir, 'xgb_model.joblib'))
    joblib.dump(scaler, os.path.join(models_dir, 'scaler.joblib'))

    # Also save the test set for the backtesting phase
    test_df = pd.concat([X_test, y_test], axis=1)
    test_df.to_csv(processed_data_path.replace('_features.csv', '_test_set.csv'), index=False)
    print("Test set saved for backtesting.")


if __name__ == '__main__':
    processed_dir = 'data/processed'
    models_directory = 'models'

    try:
        # Find the feature file
        processed_filename = [f for f in os.listdir(processed_dir) if f.endswith('_features.csv')][0]
        processed_filepath = os.path.join(processed_dir, processed_filename)

        train_model(processed_filepath, models_directory)

    except IndexError:
        print(f"Error: No feature file found in '{processed_dir}'.")
        print("Please run the feature engineering script first.")
