import geopandas as gpd
from shapely.geometry import box

from pipeline.common import clip_to_boundary


def test_only_buildings_touching_the_boundary_are_kept(tmp_path):
    boundary_path = tmp_path / "boundary.geojson"
    gpd.GeoDataFrame(geometry=[box(0, 0, 1, 1)], crs=4326).to_file(boundary_path, driver="GeoJSON")
    rows = [
        {"building_id": "inside", "geometry": box(0.2, 0.2, 0.3, 0.3)},
        {"building_id": "edge", "geometry": box(0.9, 0.9, 1.1, 1.1)},
        {"building_id": "outside", "geometry": box(5, 5, 5.1, 5.1)},
    ]
    buildings = gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)
    kept = clip_to_boundary(buildings, boundary_path)
    assert list(kept["building_id"]) == ["inside", "edge"]
