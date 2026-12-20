import argparse
from app.ingest import ingest_path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Index knowledge documents into Chroma.")
    parser.add_argument("--path", required=True, help="File or directory containing PDF, DOCX, TXT, or MD files")
    args = parser.parse_args()
    print(ingest_path(args.path))
