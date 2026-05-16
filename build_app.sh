#!/bin/bash
set -e

echo "Building Backend..."
cd backend
# Clean previous build
rm -rf build dist
# Run PyInstaller
pyinstaller storybegin.spec
cd ..

echo "Building Frontend..."
cd frontend
npm install
npm run build

echo "Packaging Electron App..."
npm run electron:build
