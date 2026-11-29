import unittest
from pathlib import Path
from src.oee_pipeline import compute_oee_metrics, get_downtime_pareto, load_csv_to_sqlite


class TestOEEPipeline(unittest.TestCase):
    def test_oee_bounds_and_pareto(self):
        load_csv_to_sqlite()
        df = compute_oee_metrics()
        self.assertFalse(df.empty)
        self.assertTrue((df["oee"] >= 0.0).all() and (df["oee"] <= 1.0).all())
        self.assertTrue((df["availability"] >= 0.0).all() and (df["availability"] <= 1.0).all())

        pareto = get_downtime_pareto(df)
        self.assertFalse(pareto.empty)
        self.assertAlmostEqual(pareto["cum_pct"].iloc[-1], 100.0, places=2)


if __name__ == "__main__":
    unittest.main()
