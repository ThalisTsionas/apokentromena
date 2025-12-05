from pathlib import Path
import pandas as pd
import ast
from dataclasses import dataclass
from dataclasses import dataclass

@dataclass
class AssignmentQueryParams:
    year_min: int = 2000
    year_max: int = 2020
    pop_min: float = 3.0
    pop_max: float = 6.0
    vote_min: float = 3.0
    vote_max: float = 5.0
    runtime_min: float = 30.0
    runtime_max: float = 60.0
    allowed_countries: tuple[str, ...] = ("US", "GB")
    language: str = "en"

def load_dataset() -> pd.DataFrame:
    project_root = Path(__file__).resolve().parent.parent
    file_path = project_root / "data" / "data_movies_clean.xlsx"
    df = pd.read_excel(file_path)
    print(f"[DATA] Raw rows: {len(df)}")
    return df

def parse_origin_country(val):
    if pd.isna(val):
        return []
    if isinstance(val, list):
        return val
    try:
        parsed = ast.literal_eval(val)
        if isinstance(parsed, list):
            return parsed
        return [str(parsed)]
    except Exception:
        return [str(val)]

def parse_list_field(val):
    if pd.isna(val):
        return []
    if isinstance(val, list):
        return val
    try:
        parsed = ast.literal_eval(val)
        if isinstance(parsed, list):
            return parsed
        return [str(parsed)]
    except Exception:
        return [str(val)]

def preprocess_dataset(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["release_date"] = pd.to_datetime(df["release_date"], errors="coerce")
    df["release_year"] = df["release_date"].dt.year

    numeric_cols = ["release_year", "popularity", "vote_average", "runtime", "vote_count"]
    df = df.dropna(subset=numeric_cols)

    df["origin_country_parsed"] = df["origin_country"].apply(parse_origin_country)
    df["genre_list"] = df["genre_names"].apply(parse_list_field)
    df["production_company_list"] = df["production_company_names"].apply(parse_list_field)
    df["original_language_lower"] = df["original_language"].astype(str).str.lower()

    print(f"[DATA] Rows after preprocessing: {len(df)}")
    return df


def build_base_pool(df: pd.DataFrame) -> pd.DataFrame:
    """
    Global φίλτρα:
      - original_language = 'en'
      - 30 <= runtime <= 240
      - vote_count >= 10
    """
    mask_lang = df["original_language_lower"] == "en"
    mask_runtime = df["runtime"].between(30, 240)
    mask_votes = df["vote_count"] >= 10

    base_df = df[mask_lang & mask_runtime & mask_votes].copy()
    print(f"[DATA] Base pool size: {len(base_df)}")
    return base_df


def apply_full_query_filters(df: pd.DataFrame, params: AssignmentQueryParams) -> pd.DataFrame:
    """
    Εφαρμόζει ΟΛΑ τα φίλτρα (numeric + categorical) με pandas.
    Χρησιμοποιείται:
      - για το global ground truth (πάνω στο base_df)
      - και για να φιλτράρουμε result sets κάθε index (KD/Quad/Range/R).
    """
    if df.empty:
        return df.copy()

    mask_year = df["release_year"].between(params.year_min, params.year_max)
    mask_pop = df["popularity"].between(params.pop_min, params.pop_max)
    mask_vote = df["vote_average"].between(params.vote_min, params.vote_max)
    mask_runtime = df["runtime"].between(params.runtime_min, params.runtime_max)

    if params.allowed_countries:
        mask_country = df["origin_country_parsed"].apply(
            lambda lst: any(c in params.allowed_countries for c in lst)
        )
    else:
        mask_country = pd.Series([True] * len(df), index=df.index)

    mask_lang = df["original_language_lower"] == params.language.lower()

    full_mask = mask_year & mask_pop & mask_vote & mask_runtime & mask_country & mask_lang
    return df[full_mask].copy()

