#!/usr/bin/env bash
set -e  # Exit on any error

echo "Install k6 with brew"
brew install k6 || true

echo "Run the Load Test with Virtual Users, testing for auto scaling"
k6 run load-test.js 

echo "Test Completed"
python3 report.py results.json