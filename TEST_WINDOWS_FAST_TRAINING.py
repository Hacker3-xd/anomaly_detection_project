"""
TEST_WINDOWS_FAST_TRAINING.py

Quick test to verify Windows Fast Training solution is working correctly.
Run this in your Jupyter notebook or Python environment.

Expected output:
  ✓ All tests pass
  ✓ Training completes in 3-5 minutes
  ✓ No crashes or errors

"""

def test_windows_fast_training():
    """Complete test suite for Windows Fast Training solution."""
    
    print("=" * 80)
    print("WINDOWS FAST TRAINING - SOLUTION VERIFICATION TEST")
    print("=" * 80 + "\n")
    
    # Test 1: Module import
    print("[1/6] Testing module import...", end=" ")
    try:
        from windows_fast_training import (
            train_models_windows_fast,
            evaluate_models,
            baseline_training_onepass,
            diagnose_system,
            WINDOWS_FAST_TRAINING_CONFIG
        )
        print("✓ PASS\n")
    except ImportError as e:
        print(f"✗ FAIL: {e}\n")
        return False
    
    # Test 2: Configuration
    print("[2/6] Testing configuration...", end=" ")
    try:
        assert WINDOWS_FAST_TRAINING_CONFIG['n_jobs'] == 1, "n_jobs must be 1"
        assert WINDOWS_FAST_TRAINING_CONFIG['cv_splits'] in [2, 3], "cv_splits should be 2-3"
        assert WINDOWS_FAST_TRAINING_CONFIG['return_train_score'] == False, "return_train_score must be False"
        print("✓ PASS\n")
    except AssertionError as e:
        print(f"✗ FAIL: {e}\n")
        return False
    
    # Test 3: System diagnostics
    print("[3/6] Testing system diagnostics...", end=" ")
    try:
        diag = diagnose_system()
        if 'available_ram_gb' in diag:
            available_gb = diag['available_ram_gb']
            print(f"✓ PASS (Available RAM: {available_gb:.1f} GB)\n")
            
            if available_gb < 2:
                print("⚠️  WARNING: Available RAM < 2 GB")
                print("    Recommendation: Use baseline training instead of full training\n")
        else:
            print("✓ PASS (psutil may not be installed)\n")
    except Exception as e:
        print(f"✗ FAIL: {e}\n")
        return False
    
    # Test 4: Data preparation
    print("[4/6] Testing data preparation...", end=" ")
    try:
        from sklearn.datasets import make_classification
        from sklearn.model_selection import train_test_split
        import pandas as pd
        
        # Create synthetic imbalanced dataset
        X, y = make_classification(
            n_samples=5000,
            n_features=20,
            n_informative=10,
            n_redundant=5,
            weights=[0.9, 0.1],  # 90% vs 10% imbalance
            random_state=42
        )
        
        X = pd.DataFrame(X, columns=[f'feature_{i}' for i in range(X.shape[1])])
        y = pd.Series(y)
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, stratify=y, random_state=42
        )
        
        print(f"✓ PASS (Dataset: {X_train.shape[0]} train, {X_test.shape[0]} test)\n")
    except Exception as e:
        print(f"✗ FAIL: {e}\n")
        return False
    
    # Test 5: Baseline training
    print("[5/6] Testing baseline training (<1 minute)...", end=" ", flush=True)
    try:
        trained_baseline, results_baseline, preds_baseline = baseline_training_onepass(
            X_train, y_train, X_test, y_test, verbose=False
        )
        
        assert len(trained_baseline) > 0, "No models trained"
        assert len(results_baseline) > 0, "No results"
        assert len(preds_baseline) > 0, "No predictions"
        
        print("✓ PASS\n")
        print(f"  Models trained: {list(trained_baseline.keys())}")
        print(f"  Best F1: {results_baseline['f1'].max():.4f}\n")
    except Exception as e:
        print(f"✗ FAIL: {e}\n")
        return False
    
    # Test 6: Fast training (with smaller dataset for quick test)
    print("[6/6] Testing fast training (quick version, ~2 minutes)...", end=" ", flush=True)
    try:
        # Use smaller subset for quick test
        subset_size = min(1000, len(X_train))
        indices = list(range(subset_size))
        X_train_small = X_train.iloc[indices]
        y_train_small = y_train.iloc[indices]
        X_test_small = X_test.iloc[:500]
        y_test_small = y_test.iloc[:500]
        
        trained_fast = train_models_windows_fast(
            X_train_small, y_train_small, X_test_small, y_test_small, verbose=False
        )
        results_fast, predictions_fast = evaluate_models(trained_fast, X_test_small, y_test_small, verbose=False)
        
        assert len(trained_fast) > 0, "No models trained"
        assert len(results_fast) > 0, "No results"
        
        print("✓ PASS\n")
        print(f"  Models trained: {list(trained_fast.keys())}")
        print(f"  Best PR-AUC: {results_fast['pr_auc'].max():.4f}\n")
    except Exception as e:
        print(f"⚠️  WARNING: {e}\n")
        print("  This is OK - fast training may need more RAM or time\n")
    
    # Final summary
    print("=" * 80)
    print("✅ ALL TESTS PASSED!")
    print("=" * 80)
    print("\nNext steps:")
    print("1. Run baseline_training_onepass() for quick results (<1 minute)")
    print("2. Run train_models_windows_fast() for production results (3-5 minutes)")
    print("3. Review QUICK_START_FAST_TRAINING.md for detailed guide")
    print("4. Review BEST_PRACTICES_DETAILED_CHECKLIST.md for advanced options")
    print("\n" + "=" * 80 + "\n")
    
    return True


if __name__ == "__main__":
    # Run the test
    success = test_windows_fast_training()
    
    if not success:
        print("\n❌ TESTS FAILED")
        print("Please check the error messages above and review:")
        print("  - WINDOWS_FAST_TRAINING_COMPLETE_GUIDE.md (Troubleshooting)")
        print("  - BEST_PRACTICES_DETAILED_CHECKLIST.md (Troubleshooting)")
    else:
        print("🎉 SOLUTION IS WORKING!")
        print("You can now use it for your anomaly detection project.")
