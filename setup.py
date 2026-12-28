from setuptools import setup, find_packages

setup(
    name="terrapulse",
    version="0.1.0",
    description="Agricultural disruption intelligence pipeline for Andhra Pradesh",
    author="TerraPulse Team",
    python_requires=">=3.10",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    install_requires=[
        "pandas>=2.1",
        "numpy>=1.26",
        "requests>=2.31",
        "python-dotenv>=1.0",
        "pyyaml>=6.0",
        "cerberus>=1.3",
        "jsonschema>=4.20",
        "tenacity>=8.2",
        "tabulate>=0.9",
        "mysql-connector-python>=8.0,<10",
        "fastapi>=0.110,<1",
        "uvicorn[standard]>=0.29,<1",
    ],
)
