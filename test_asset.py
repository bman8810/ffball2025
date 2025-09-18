"""Simple test asset to verify materialization works."""

from dagster import asset, MaterializeResult
import pandas as pd


@asset
def test_simple_asset() -> MaterializeResult:
    """A simple test asset without partitions."""

    # Create some simple test data
    data = {
        "player_name": ["Tom Brady", "Aaron Rodgers", "Josh Allen"],
        "position": ["QB", "QB", "QB"],
        "team": ["TB", "GB", "BUF"],
        "projected_points": [22.5, 21.8, 23.2]
    }

    df = pd.DataFrame(data)

    return MaterializeResult(
        metadata={
            "num_records": len(df),
            "preview": df.head().to_dict()
        }
    )