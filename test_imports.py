from importlib import import_module, metadata


PACKAGES = [
    ("fastapi", "fastapi"),
    ("langchain", "langchain"),
    ("langchain-community", "langchain_community"),
    ("langchain-core", "langchain_core"),
    ("langchain-google-genai", "langchain_google_genai"),
    ("langchain-groq", "langchain_groq"),
    ("loguru", "loguru"),
    ("pinecone", "pinecone"),
    ("pydantic", "pydantic"),
    ("pypdf", "pypdf"),
    ("python-dotenv", "dotenv"),
    ("python-multipart", "multipart"),
    ("requests", "requests"),
    ("tqdm", "tqdm"),
    ("uvicorn", "uvicorn"),
]


def package_version(distribution_name):
    try:
        return metadata.version(distribution_name)
    except metadata.PackageNotFoundError:
        return "version unknown"


def main():
    failures = []

    for distribution_name, import_name in PACKAGES:
        try:
            import_module(import_name)
            version = package_version(distribution_name)
            print(f"OK   {distribution_name} ({import_name}) - {version}")
        except Exception as exc:
            failures.append((distribution_name, import_name, exc))
            print(f"FAIL {distribution_name} ({import_name}) - {exc}")

    if failures:
        print("\nMissing or broken packages:")
        for distribution_name, import_name, exc in failures:
            print(f"- {distribution_name} import '{import_name}': {exc}")
        raise SystemExit(1)

    print("\nAll project packages imported successfully.")


if __name__ == "__main__":
    main()
