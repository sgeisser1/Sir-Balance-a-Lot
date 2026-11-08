from setuptools import setup, find_packages

setup(
    name='sir_balance_a_lot',
    version='0.1.0',
    description='Reinforcement Learning from ground to sim to real with inverted pendulums',
    author='Max Greiner, Stephan Geisser',
    packages=find_packages(),
    install_requires=[
        'numpy',
        'torch',
        'matplotlib',
        'tqdm'
    ],
    classifiers=[
        'Programming Language :: Python :: 3',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
    ],
    python_requires='>=3.9',
    include_package_data=True,
)