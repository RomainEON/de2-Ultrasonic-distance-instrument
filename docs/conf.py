import os
import sys

sys.path.insert(0, os.path.abspath('../src'))
sys.path.insert(0, os.path.abspath('../src/drivers'))

project = 'Ultrasonic Distance Instrument'
copyright = '2026, Manuel BEAUZOR, Romain EON, Roberto NATRELLA'
author = 'Manuel BEAUZOR, Romain EON, Roberto NATRELLA'
release = '1.0'

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.viewcode',
]

autodoc_mock_imports = [
    'machine',
    'micropython',
    'framebuf',
    'uasyncio',
    'utime',
    'sh1106',
]

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

html_theme = 'sphinx_rtd_theme'