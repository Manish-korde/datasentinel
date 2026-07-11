import sys
from core.ingest import load_csv
from core.profiling import profile
from core.analysis import analyze
from core.reporter import generate_report


def main(filepath: str):
    print(f"\nLoading: {filepath}")
    df, metadata = load_csv(filepath)
    print(f"Loaded {len(df)} rows - profiling...")

    result = profile(df, metadata)

    print("Running analysis...")
    analysis = analyze(result, df)

    paths = generate_report(result, analysis=analysis)

    print(f"\nReport saved:")
    print(f"  TXT  : {paths['txt']}")
    print(f"  JSON : {paths['json']}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python main.py <path_to_csv>")
        sys.exit(1)
    main(sys.argv[1])
