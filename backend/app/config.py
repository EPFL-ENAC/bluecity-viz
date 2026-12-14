"""Configuration settings."""

from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    # A settings error is printed at startup, so it must not show the values.
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", hide_input_in_errors=True
    )

    # Production is the default, so a deployment that forgets to set anything
    # refuses to start instead of running open. The Makefiles and the tests set
    # ENVIRONMENT=development.
    environment: Literal["development", "production"] = "production"

    app_name: str = "BlueCity Traffic Analysis API"
    app_version: str = "0.2.0"

    # Graph settings
    graph_path: str = "data/lausanne.graphml"
    default_weight: str = "travel_time"

    # OD pairs. Every frequency, betweenness and CO2 value a user sees comes
    # from this set, so the count changes the results.
    #
    # od_pairs_max is sampled and routed once at startup. A request asks for a
    # number of pairs N and gets the FIRST N pairs of that set, so a result at
    # 20,000 is a subset of the one at 76,400: more pairs means the same trips
    # plus extra ones, never a different sample.
    od_pairs: int = 20_000  # default N when a request does not say
    od_pairs_max: int = 76_400  # sampled at startup, the largest N allowed

    # Areas kept in memory at the same time. One area is its mirror, its OD
    # pairs, its baseline and its payloads: about 25 MB at 76,400 pairs on a
    # Lausanne-sized graph. Each node weighting a user asks for adds its own
    # sample and baseline, 15 to 25 MB more, so all four come near 100 MB.
    # The budget counts what an area holds; the process RSS runs higher
    # because the allocator keeps the routing buffers, so leave headroom.
    # The default area (Lausanne) is pinned and never dropped.
    area_memory_budget_mb: int = 1024
    area_max_count: int = 20

    # The Swiss road graph, cut in cells. Every routing area is cut from it,
    # the default one too. Missing means no routing at all, only CVRP.
    swiss_graph_dir: str = "data/swiss_graph"
    # The default area: a circle on Lausanne, built and pinned at startup, and
    # what a request with no area_id runs on. 6 km holds 75 % of the old
    # city graph and 90 to 100 % of the waste points. The frontend has the
    # same circle (DEFAULT_AREA in services/trafficAnalysis.ts).
    default_area_lon: float = 6.633
    default_area_lat: float = 46.52
    default_area_radius_m: float = 6000.0
    # The Swiss municipalities (swissBOUNDARIES3D, simplified). Missing means
    # an area can only be a circle.
    municipalities_path: str = "data/swiss_communes.parquet"

    # What an area must look like for the tool to run on it. The node cap is
    # about twice Lausanne (4,771 nodes, 10,854 edges), which keeps a
    # recalculate around a second.
    # 500 junctions, measured on the country store: every Swiss town passes at
    # a 3 km radius (the thinnest are Chur 534 and Neuchatel 542) and every
    # alpine or lake spot is still refused (the densest is Davos at 175). At
    # 1000 the tool only worked in the six biggest cities.
    area_min_junctions: int = 500  # the OD sampler pool, not every node
    area_max_nodes: int = 10_000
    area_max_edges: int = 20_000
    area_min_scc_fraction: float = 0.9
    area_min_radius_m: float = 500.0
    area_max_radius_m: float = 10_000.0
    # Road length of the network daily_km_driven was calibrated on (Lausanne).
    reference_network_km: float = 1547.0

    # CVRP settings
    # Directory containing *_final_clustered_centroids.csv files.
    cvrp_centroids_dir: str = "data"

    # API settings
    api_v1_prefix: str = "/api/v1"

    # Browser origins allowed to call the API. Set CORS_ORIGINS to a JSON list
    # in production, for example '["https://bluecity.epfl.ch"]'.
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Shared key checked on /api/v1 endpoints. Empty means no auth, and that is
    # only allowed in development.
    api_key: str = ""

    # Calls per minute, for one client IP, on the endpoints that cost CPU.
    # 0 turns a limit off. A workshop room can share one IP, so keep them wide.
    rate_limit_areas: int = 20
    rate_limit_recalculate: int = 60
    rate_limit_baseline: int = 120
    rate_limit_cvrp_solve: int = 10

    # Root log level (DEBUG, INFO, WARNING, ...).
    log_level: str = "INFO"

    @model_validator(mode="after")
    def _production_needs_a_key(self) -> Self:
        if self.environment == "production" and not self.api_key.strip():
            raise ValueError(
                "API_KEY is empty. Set it, or set ENVIRONMENT=development to run without a key."
            )
        return self


settings = Settings()
