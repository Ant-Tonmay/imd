#!/usr/bin/env python3
"""Setup script for imd - Interactive Markdown Editor."""

from setuptools import setup, find_packages
import os

# Read the README for long description
def read_file(filename):
    here = os.path.abspath(os.path.dirname(__file__))
    filepath = os.path.join(here, filename)
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    return ''

setup(
    name='imd-editor',
    version='1.0.0',
    description='A vim-flavored Markdown editor with live preview for the terminal',
    long_description=read_file('README.md'),
    long_description_content_type='text/markdown',
    author='Your Name',
    author_email='your.email@example.com',
    url='https://github.com/yourusername/imd',
    license='MIT',
    
    # Package configuration
    py_modules=[
        'imd',
        'editor',
        'ui_manager',
        'key_handler',
        'render',
        'command_runner',
        'cursor_manager',
        'edit_operations',
        'history_manager',
        'config',
        'utility',
    ],
    
    # Entry point for the command-line tool
    entry_points={
        'console_scripts': [
            'imd=imd:main',
        ],
    },
    
    # Python version requirement
    python_requires='>=3.8',
    
    # No external dependencies - uses only standard library!
    install_requires=[],
    
    # Classifiers
    classifiers=[
        'Development Status :: 4 - Beta',
        'Environment :: Console',
        'Intended Audience :: Developers',
        'Intended Audience :: End Users/Desktop',
        'License :: OSI Approved :: MIT License',
        'Operating System :: POSIX :: Linux',
        'Operating System :: MacOS :: MacOS X',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.8',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Topic :: Text Editors',
        'Topic :: Text Processing :: Markup :: Markdown',
    ],
    
    keywords='markdown editor vim terminal curses',
)
