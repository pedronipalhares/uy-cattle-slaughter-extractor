"""
Utility functions for extractors

This module provides utilities that work regardless of where the extractors are run from.
"""
import os
import sys
import time
from pathlib import Path

# Add robust path resolution to ensure imports work from any context
def _setup_paths():
    """Setup Python paths to ensure imports work from any context"""
    current_dir = Path(__file__).parent.absolute()
    root_dir = current_dir.parent.absolute()
    
    # Add both the extractors directory and the root directory to Python path
    paths_to_add = [str(current_dir), str(root_dir)]
    
    for path in paths_to_add:
        if path in sys.path:
            sys.path.remove(path)
        sys.path.insert(0, path)

# Call path setup immediately when this module is imported
_setup_paths()

# Now we can safely import other modules
from dotenv import load_dotenv
import pandas as pd

def get_api_key(key_name="USDA_API_KEY"):
    """
    Get the API key from environment variables or prompt the user.
    
    Args:
        key_name (str): The name of the environment variable containing the API key
        
    Returns:
        str: The API key
        
    Raises:
        SystemExit: If no API key is provided
    """
    # Load environment variables from .env file if it exists
    load_dotenv(__import__('pathlib').Path(__file__).resolve().parents[1] / '.env')
    
    # Get the API key from environment variables
    api_key = os.getenv(key_name)
    
    # If API key is not set, prompt the user
    if not api_key:
        raise RuntimeError(f"Missing {key_name}: set it in the environment or .env before running")
    
    return api_key

def get_datasets_dir() -> Path:
    """Get the path to the datasets directory"""
    from runtime_config import datasets_dir
    return datasets_dir()


def get_assets_dir() -> Path:
    """Get the configured asset root, including isolated workflow overrides."""
    from runtime_config import assets_dir
    return assets_dir()

def ensure_datasets_dir() -> Path:
    """Ensure the datasets directory exists and return its path"""
    datasets_dir = get_datasets_dir()
    datasets_dir.mkdir(parents=True, exist_ok=True)
    return datasets_dir

def touch_file(file_path):
    """
    Update the file's modification time to ensure it's recognized as changed.
    
    Args:
        file_path (str or Path): Path to the file to touch
        
    Returns:
        bool: True if the file was touched, False otherwise
    """
    file_path = Path(file_path)
    if file_path.exists():
        # Update the modification time to current time
        current_time = time.time()
        os.utime(file_path, (current_time, current_time))
        return True
    return False

def save_dataset(df, filename, index=False, compression='infer', encoding='utf-8'):
    """
    Save a dataframe to the datasets directory and ensure the file timestamp is updated.
    
    Args:
        df (pd.DataFrame): DataFrame to save
        filename (str): Name of the file to save
        index (bool): Whether to save the index
        compression (str): Compression type (e.g., 'infer', 'gzip')
        encoding (str): Text encoding to use (default: 'utf-8')
        
    Returns:
        Path: The path to the saved file
    """
    datasets_dir = ensure_datasets_dir()
    file_path = datasets_dir / filename
    
    if not file_path.resolve().is_relative_to(datasets_dir.resolve()):
        raise ValueError(f"Dataset output escapes configured root: {filename}")
    from utils.atomic_io import atomic_write
    # A failed write must leave the previous CSV intact. Explicit compression
    # keeps suffix inference correct even for a temporary filename.
    atomic_write(file_path, lambda path: df.to_csv(path, index=index,
                 compression=compression, encoding=encoding))
    
    return file_path

# Prevent this script from being run directly
if __name__ == "__main__":
    print("This is a utility module and should not be run directly.")
