from setuptools import setup


setup(
    name="git-workflow-automator",
    version="0.1.0",
    description="Git Workflow Automator CLI",
    url="https://github.com/rishabh/gcli",
    license="MIT",
    py_modules=["gwa"],
    python_requires=">=3.9",
    install_requires=["tomli>=2.0.1; python_version < '3.11'"],
    entry_points={"console_scripts": ["gwa=gwa:main"]},
)
