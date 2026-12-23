"""Smoke tests: feature math and a synthetic capitulation sequence."""
import main


def test_rsi_bounds():
    assert main.rsi([100.0] * 20) == 100.0
    falling = [100.0 - i for i in range(20)]
    assert main.rsi(falling) < 5.0


def test_features():
    closes = [100.0] * 12 + [96.0]
    f = main.features(closes)
    assert abs(f["r12"] - (-0.04)) < 1e-9
    assert f["vol"] >= 0.002


if __name__ == "__main__":
    test_rsi_bounds()
    test_features()
    print("ok")
