"""
Environment Constants Configuration

Settings for the Orphan Finder and Cleanup tool.

Steps:
    Step 1: Find orphans (entities without parent relationships)
    Step 2: Delete orphan entities
"""

# =============================================================================
# ENVIRONMENT SETTINGS
# =============================================================================
ENV_NAME = "manage.rdpenggdev03.riversand-dataplatform.com"
TENANT_NAME = "cx360dev03"
WEB_PORT = "8080"               # port for grmappservice

use_proxy = True
ENTITIES_FILE = "data/entities.json"          # source entities file (array of {id, type} objects)
GRM_INPUT_FILE = "data/grm-entity-ids.json"   # JSON array of entity IDs (extracted from ENTITIES_FILE)
GRM_ENTITY_TYPE = "synsourceaccount"          # entity type for processgrm
GRM_OUTPUT_FILE = "data/grm-results.json"     # where responses are stored


# =============================================================================
# CONCURRENCY / SWEEP / RUN OUTPUT SETTINGS (used by process_grm.py CLI)
# =============================================================================
DEFAULT_CONCURRENCY = 1              # matches sequential (one-at-a-time) behavior
DEFAULT_REQUESTS = None              # None => use all IDs loaded from the source file

# DEFAULT_CONCURRENCY = 20              # matches sequential (one-at-a-time) behavior
# DEFAULT_REQUESTS = 1              # None => use all IDs loaded from the source file

SWEEP_START_CONCURRENCY = 5
SWEEP_CONCURRENCY_STEP = 5
SWEEP_MAX_CONCURRENCY = 200
SWEEP_REQUESTS_PER_ROUND = 100
SWEEP_MAX_ROUNDS = 50

SWEEP_ERROR_RATE_THRESHOLD = 0.05          # break if >5% of a round's requests fail
SWEEP_LATENCY_DEGRADATION_FACTOR = 3.0     # break if p95 > 3x round-1's baseline p95
SWEEP_PLATEAU_ROUNDS = 2                   # break if throughput doesn't improve for N rounds

RUNS_DIR = "data/runs"    # every run writes its results to RUNS_DIR/<run-id>/

# Bearer token for API authentication (update as needed)




# /Ignore the below part for Gass NFR ********************************************************************************************************





BEARER_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiIsIng1dCI6IlFaZ045SHFOa0dORU00R2VLY3pEMDJQY1Z2NCIsImtpZCI6IlFaZ045SHFOa0dORU00R2VLY3pEMDJQY1Z2NCJ9.eyJhdWQiOiJhcGk6Ly8zMzYzMWYwMy00OGZlLTRiOWUtYTg2My1iMDkzY2UwZTI1MjEiLCJpc3MiOiJodHRwczovL3N0cy53aW5kb3dzLm5ldC9iMGRkNTRlMC1iZGU0LTQyNzUtOTllOC04ODRiYTk5ZWI1NDEvIiwiaWF0IjoxNzc1NTQ0NjU1LCJuYmYiOjE3NzU1NDQ2NTUsImV4cCI6MTc3NTU3Mzc1NSwiYWNyIjoiMSIsImFpbyI6IkFZUUFlLzhiQUFBQSszaFNzWmVSazNJdXJ4YVJKWmpRVUpTekZSSE1UZ05NOE5iNlNqOWVSZE1RUlBkRk9DTUZhWlZaOUhRL2habnlPY0dnMVduZjcvaDhwd2grMmwzUm10RWRlSmg4ZFZiSDJkWW9ObVROTVoxWE9zU2gxOHJDMExtUC9TL1JLdFpaVVIxMmZGQThwK2F0NjhPdjVFWDAyS2NxTUpDTjN6cmtmaVB2L3hyVWJHND0iLCJhbXIiOlsicHdkIl0sImFwcGlkIjoiMzM2MzFmMDMtNDhmZS00YjllLWE4NjMtYjA5M2NlMGUyNTIxIiwiYXBwaWRhY3IiOiIxIiwiZW1haWwiOiJ2aW5heWFrYS5kYXlhbmFuZEBzeW5kaWdvLmNvbSIsImdyb3VwcyI6WyIzYmNkZjk5Yi0xYTUxLTQzODQtODcxOC1mMjA3ZDVmODU3Y2QiLCJjZmVmMDJkYy00Njc3LTQzNDEtYjI0OC1lY2I0ZTUyMGRkZmQiLCJiZDJlMzE1Yy1lNTdhLTQ3OTUtOTQ4OC1mYzEyN2VlMzU5MjAiLCJiNWJhYzUwYy1jZDhkLTQ2NjYtODE3OC1jMWYyNmI4YWNmN2UiXSwiaWRwIjoiaHR0cHM6Ly9zdHMud2luZG93cy5uZXQvZjk3ZGY5NDMtZTAwNi00ZGRiLTg5YWItN2MyNjZjYTFlMGJkLyIsImlwYWRkciI6IjQ5LjM3LjI1MS4xOTMiLCJuYW1lIjoiVmluYXlha2EgRGF5YW5hbmQiLCJvaWQiOiI1YWVhNDBiMy0xNTk2LTRjZTctYmZjNS1hODliZjcyNGFlM2QiLCJyaCI6IjEuQVZFQTRGVGRzT1M5ZFVLWjZJaExxWjYxUVFNZll6UC1TSjVMcUdPd2s4NE9KU0VBQVBaUkFBLiIsInNjcCI6ImdldC50b2tlbiIsInNpZCI6IjAwMjA2MTJhLWUyODgtOTVjMS02ZDJiLWZlMTlkNjI1MjBhNCIsInN1YiI6ImxISm5DVjM2SDE5NUV3dnJFTTNyLWs0cFoxN1Vic1d3Smk0OGt2aWphSzAiLCJ0aWQiOiJiMGRkNTRlMC1iZGU0LTQyNzUtOTllOC04ODRiYTk5ZWI1NDEiLCJ1bmlxdWVfbmFtZSI6InZpbmF5YWthLmRheWFuYW5kQHN5bmRpZ28uY29tIiwidXRpIjoidlZBY2JQS0kzazJBSXNOVkluRkVBQSIsInZlciI6IjEuMCIsInhtc19mdGQiOiIxV2hTTk1MWFVqM0kxLUJYcXZVMGZfZlo2eC1NWEIzRFVfd05OaGxKNDdJQmRYTnViM0owYUMxa2MyMXoifQ.VbCRvPvvXvRrITwjBehBHMWPs61SO1T0JO4n18MnmLKHNubGfhe8BacUK084thX5r-I57hSw6vw3DdPcOKExMKcru7iZchawaYCnwiix9fzJg9P9ATWJZ4uO74_YvP8wSfHakcO91pZ2xMe8SrpJX0eMshFy3RteK52b1xuwFXpV0Sv_6YxC_1tzWfUDZBzwTYZc19yKHeNSDdUKiwlcH_yOS6kUV5p3UrJv8Vv6cRQwgnoBdgLqRed-nsp0qwLfCRLYwPgIL54gMRhcYJ54qkYDiVosqyGrhrMo1kULRzylYOhrcDvu90KgAxta_OsDFCXPxbV_cs8su-v7yaX48Q"


# =============================================================================
# ENTITY TYPE CONFIGURATION
# =============================================================================
ORPHAN_TYPE = "customerSite"
PARENT_ENTITY_TYPE = "basecustomeraccount"
ORPHAN_REL_NAME = "issourceof"


# =============================================================================
# BATCH PROCESSING SETTINGS
# =============================================================================
entity_batch_size = 2000
platform_batch_size = 2000
search_terms = 10000


# =============================================================================
# CONCURRENCY SETTINGS
# =============================================================================
MAX_WORKERS = 10
FILE_WORKERS = 4


# =============================================================================
# WORKFLOW CONTROL FLAGS
# =============================================================================
FETCH_ENTITIES_FIRST = True


# =============================================================================
# OUTPUT DIRECTORY PATHS
# =============================================================================
CUSTOMER_SITE_IDS_PATH = f"data/{ORPHAN_TYPE}-ids"

result_orphan_entity_folder_path = f"data/Orphan-{ORPHAN_TYPE}"
result_linked_entity_folder_path = f"data/Linked-{ORPHAN_TYPE}"
cross_verified_orphan_entity_folder_path = f"data/Cross-Verified-Orphan-{ORPHAN_TYPE}"
migrated_entities_path = f"data/migrated-entities/{ORPHAN_TYPE}"

MAX_DEPTH_EXCEEDED_PATH = "data/max-depth-exceeded-query"





