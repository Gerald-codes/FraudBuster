#!/bin/bash

# Enhanced Load Test with Per-Service K8s Metrics Collection
# Generates comprehensive HTML report with CPU PERCENTAGE graphs

set -e

NAMESPACE="fraud-buster"
OUTPUT_DIR="load-test-results-$(date +%Y%m%d-%H%M%S)"

echo "Fraud Buster - Enhanced Load Test"
echo "=========================================="
echo ""

# Create output directory
mkdir -p "$OUTPUT_DIR"
cd "$OUTPUT_DIR"

echo "Results will be saved to: $(pwd)"
echo ""

# Check prerequisites
if ! command -v k6 &> /dev/null; then
    echo "ERROR: k6 not installed!"
    echo "Install with: brew install k6  (macOS)"
    echo "Or visit: https://k6.io/docs/getting-started/installation/"
    exit 1
fi

if ! kubectl get ns $NAMESPACE &> /dev/null; then
    echo "ERROR: Namespace $NAMESPACE not found!"
    exit 1
fi

# Function to capture K8s metrics
capture_k8s_metrics() {
    local timestamp=$(date +%s)
    
    # Capture HPA status for ALL services
    kubectl get hpa -n $NAMESPACE -o json > "hpa-${timestamp}.json"
    
    # Capture pod status
    kubectl get pods -n $NAMESPACE -o json > "pods-${timestamp}.json"
    
    # Capture pod metrics (CPU/Memory)
    kubectl top pods -n $NAMESPACE --no-headers > "metrics-${timestamp}.txt" 2>/dev/null || true
    
    # Capture events
    kubectl get events -n $NAMESPACE --sort-by='.lastTimestamp' > "events-${timestamp}.txt"
}

# Capture initial state
echo "Capturing initial Kubernetes state..."
capture_k8s_metrics
kubectl get hpa,pods -n $NAMESPACE > initial-state.txt
echo "Initial state captured"
echo ""

# Start background monitoring (every 5 seconds)
echo "Starting background monitoring (every 5s)..."
(
    while true; do
        sleep 5
        capture_k8s_metrics
    done
) &
MONITOR_PID=$!

# Cleanup function
cleanup() {
    echo ""
    echo "Stopping background monitoring..."
    kill $MONITOR_PID 2>/dev/null || true
    
    echo "Capturing final state..."
    capture_k8s_metrics
    kubectl get hpa,pods -n $NAMESPACE > final-state.txt
    
    echo "All metrics captured!"
}

trap cleanup EXIT

# Copy k6 test file to output directory
echo "Copying k6 test file..."
if [ -f "../load-test.js" ]; then
    cp ../load-test.js ./load-test.js
    echo "Test file copied"
elif [ -f "load-test.js" ]; then
    echo "Test file already present"
else
    echo "ERROR: load-test.js not found!"
    echo "   Please make sure load-test.js is in the parent directory"
    exit 1
fi
echo ""

# Run k6 load test
echo "Starting k6 load test..."
echo "   Duration: ~6.5 minutes"
echo "   Peak load: 125 concurrent users"
echo ""

# Run k6 (will generate summary.html and summary.json)
k6 run load-test.js 2>&1 | tee k6-output.log

echo ""
echo "Load test completed!"
echo ""

# Wait a bit for final metrics
sleep 5

echo "Generating enhanced per-service report..."
echo ""

# Generate the enhanced report with per-service graphs
cd ..
python3 - <<'PYTHON_SCRIPT'
#!/usr/bin/env python3
"""
Enhanced Report Generator - Per-Service Autoscaling Visualization
Shows CPU as PERCENTAGE of requested resources
"""

import json
import glob
import os
from datetime import datetime

# Find the latest test results directory
output_dirs = sorted([d for d in glob.glob("load-test-results-*") if os.path.isdir(d)])
if not output_dirs:
    print("ERROR: No test results directory found!")
    exit(1)

output_dir = output_dirs[-1]
os.chdir(output_dir)
print(f"Processing results in: {output_dir}")

# Read k6 results
try:
    with open('summary.json', 'r') as f:
        k6_data = json.load(f)
    print("Loaded k6 summary data")
except FileNotFoundError:
    print("ERROR: summary.json not found!")
    exit(1)

# Parse HPA data for ALL services
hpa_files = sorted(glob.glob('hpa-*.json'))
service_timelines = {}  # service_name -> [{timestamp, replicas, desired, cpu}, ...]

print(f"Processing {len(hpa_files)} HPA snapshots...")

for hpa_file in hpa_files:
    with open(hpa_file, 'r') as f:
        hpa_data = json.load(f)
        timestamp = int(hpa_file.split('-')[1].split('.')[0])
        
        for item in hpa_data.get('items', []):
            service_name = item['metadata']['name'].replace('-hpa', '')
            
            if service_name not in service_timelines:
                service_timelines[service_name] = []
            
            status = item.get('status', {})
            current_replicas = status.get('currentReplicas', 0)
            desired_replicas = status.get('desiredReplicas', 0)
            
            # Get CPU utilization
            cpu_utilization = 0
            current_metrics = status.get('currentMetrics', [])
            for metric in current_metrics:
                if metric.get('type') == 'Resource':
                    resource = metric.get('resource', {})
                    if resource.get('name') == 'cpu':
                        cpu_utilization = resource.get('current', {}).get('averageUtilization', 0)
                        break
            
            service_timelines[service_name].append({
                'timestamp': timestamp,
                'replicas': current_replicas,
                'desired': desired_replicas,
                'cpu': cpu_utilization
            })

# Sort each timeline by timestamp
for service in service_timelines:
    service_timelines[service] = sorted(service_timelines[service], key=lambda x: x['timestamp'])

print(f"Processed {len(service_timelines)} services with HPA:")
for service, timeline in service_timelines.items():
    min_r = min(t['replicas'] for t in timeline) if timeline else 0
    max_r = max(t['replicas'] for t in timeline) if timeline else 0
    print(f"   - {service}: {len(timeline)} data points (scaled {min_r} -> {max_r})")

# Parse pod metrics for ALL pods - CALCULATE PERCENTAGE
metrics_files = sorted(glob.glob('metrics-*.txt'))
all_services_cpu = {}  # service_name -> [{timestamp, avg_cpu_millicores, avg_cpu_percent, pod_count}, ...]

# Define CPU requests per service (in millicores)
# TODO: Update these values to match your actual deployment YAML files
CPU_REQUESTS = {
    'flask-app': 500,
    'mongo-store': 100,
    'mongo': 200,
    'redis': 100,
    'relevance-scorer': 500,
    'review-classifier': 500,
    'scraper': 100,
    'scheduler': 250
}

print(f"\nProcessing {len(metrics_files)} metrics snapshots...")
print(f"Using CPU requests: {CPU_REQUESTS}")

for metrics_file in metrics_files:
    timestamp = int(metrics_file.split('-')[1].split('.')[0])
    service_data = {}
    
    with open(metrics_file, 'r') as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 3:
                pod_name = parts[0]
                # Extract service name from pod name
                service = '-'.join(pod_name.split('-')[:-2]) if '-' in pod_name else pod_name
                
                cpu_str = parts[1].replace('m', '')
                
                try:
                    cpu_millicores = int(cpu_str)
                    
                    if service not in service_data:
                        service_data[service] = {'cpus_millicores': [], 'count': 0}
                    
                    service_data[service]['cpus_millicores'].append(cpu_millicores)
                    service_data[service]['count'] += 1
                except ValueError:
                    pass
    
    # Calculate averages and store (both millicores AND percentage)
    for service, data in service_data.items():
        if service not in all_services_cpu:
            all_services_cpu[service] = []
        
        avg_cpu_millicores = sum(data['cpus_millicores']) / len(data['cpus_millicores']) if data['cpus_millicores'] else 0
        
        # Calculate percentage based on CPU request
        cpu_request = CPU_REQUESTS.get(service, 500)  # Default to 500m if unknown
        avg_cpu_percent = (avg_cpu_millicores / cpu_request) * 100 if cpu_request > 0 else 0
        
        all_services_cpu[service].append({
            'timestamp': timestamp,
            'avg_cpu_millicores': avg_cpu_millicores,
            'avg_cpu_percent': avg_cpu_percent,
            'pod_count': data['count']
        })

# Sort timelines
for service in all_services_cpu:
    all_services_cpu[service] = sorted(all_services_cpu[service], key=lambda x: x['timestamp'])

print(f"\nProcessed CPU metrics for {len(all_services_cpu)} services:")
for service, timeline in sorted(all_services_cpu.items()):
    if timeline:
        avg_pct = sum(t['avg_cpu_percent'] for t in timeline) / len(timeline)
        avg_mc = sum(t['avg_cpu_millicores'] for t in timeline) / len(timeline)
        max_pct = max(t['avg_cpu_percent'] for t in timeline)
        print(f"   - {service}: {len(timeline)} points | avg {avg_pct:.1f}% ({avg_mc:.0f}m) | peak {max_pct:.1f}%")

# Extract k6 metrics
http_req_duration = k6_data['metrics']['http_req_duration']['values']
http_reqs = k6_data['metrics']['http_reqs']['values']
success_rate = k6_data['metrics']['success_rate']['values']['rate']
vus_max = k6_data['metrics']['vus_max']['values']['max']

# Prepare chart data
if service_timelines or all_services_cpu:
    timestamps_sources = []
    if service_timelines:
        timestamps_sources.extend([t['timestamp'] for timeline in service_timelines.values() for t in timeline])
    if all_services_cpu:
        timestamps_sources.extend([t['timestamp'] for timeline in all_services_cpu.values() for t in timeline])
    
    base_timestamp = min(timestamps_sources)
    all_timestamps = sorted(set(timestamps_sources))
    time_labels = [f"{(ts - base_timestamp)//60}m{(ts - base_timestamp)%60}s" for ts in all_timestamps]
    
    service_colors = {
        'flask-app': 'rgb(102, 126, 234)',
        'mongo-store': 'rgb(255, 99, 132)',
        'mongo': 'rgb(220, 53, 69)',
        'redis': 'rgb(255, 87, 51)',
        'relevance-scorer': 'rgb(75, 192, 192)',
        'review-classifier': 'rgb(153, 102, 255)',
        'scraper': 'rgb(255, 159, 64)',
        'scheduler': 'rgb(54, 162, 235)'
    }
else:
    base_timestamp = 0
    time_labels = []
    service_colors = {}

# Generate HTML report
html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Fraud Buster - Per-Service Autoscaling Report (CPU %)</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            margin: 0;
        }}
        .container {{
            max-width: 1800px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }}
        .header h1 {{ font-size: 2.5em; margin-bottom: 10px; }}
        .header p {{ font-size: 1.2em; opacity: 0.9; }}
        .content {{ padding: 40px; }}
        .section {{ margin-bottom: 50px; }}
        .section h2 {{
            color: #667eea;
            font-size: 2em;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #667eea;
        }}
        .chart-container {{
            position: relative;
            height: 500px;
            margin: 30px 0;
            background: white;
            border-radius: 8px;
            padding: 30px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }}
        .metric-card {{
            background: #f8f9fa;
            border-left: 4px solid #667eea;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .metric-card.success {{ border-left-color: #28a745; }}
        .metric-card h3 {{
            color: #667eea;
            font-size: 0.9em;
            text-transform: uppercase;
            margin-bottom: 10px;
            font-weight: 600;
        }}
        .metric-card .value {{
            font-size: 2em;
            font-weight: bold;
            color: #333;
        }}
        .metric-card .label {{
            color: #666;
            font-size: 0.9em;
            margin-top: 5px;
        }}
        .legend {{
            display: flex;
            flex-wrap: wrap;
            gap: 20px;
            margin: 20px 0;
            padding: 15px;
            background: #f8f9fa;
            border-radius: 8px;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .legend-color {{
            width: 20px;
            height: 20px;
            border-radius: 4px;
        }}
        .threshold-box {{
            display: flex;
            gap: 20px;
            margin: 20px 0;
            padding: 15px;
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            border-radius: 4px;
        }}
        .threshold-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 0.9em;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        th {{
            background: #667eea;
            color: white;
            padding: 15px;
            text-align: left;
            font-weight: 600;
        }}
        td {{
            padding: 12px 15px;
            border-bottom: 1px solid #ddd;
        }}
        tr:hover {{ background: #f8f9fa; }}
        .scale-up {{ color: #28a745; font-weight: bold; }}
        .scale-down {{ color: #dc3545; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Fraud Buster - Per-Service Autoscaling Report</h1>
            <p>CPU Shown as Percentage of Requested Resources</p>
            <p style="font-size: 0.9em; opacity: 0.8;">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        
        <div class="content">
            <!-- Executive Summary -->
            <div class="section">
                <h2>Executive Summary</h2>
                <div class="metrics-grid">
                    <div class="metric-card success">
                        <h3>Success Rate</h3>
                        <div class="value">{success_rate*100:.1f}%</div>
                        <div class="label">{k6_data['metrics']['success_rate']['values']['passes']:,} / {k6_data['metrics']['success_rate']['values']['passes'] + k6_data['metrics']['success_rate']['values']['fails']:,} checks</div>
                    </div>
                    <div class="metric-card">
                        <h3>Total Requests</h3>
                        <div class="value">{http_reqs['count']:,}</div>
                        <div class="label">{http_reqs['rate']:.1f} req/s</div>
                    </div>
                    <div class="metric-card">
                        <h3>P95 Latency</h3>
                        <div class="value">{http_req_duration['p(95)']:.1f}ms</div>
                        <div class="label">Median: {http_req_duration['med']:.1f}ms</div>
                    </div>
                    <div class="metric-card">
                        <h3>Peak VUs</h3>
                        <div class="value">{vus_max}</div>
                        <div class="label">Concurrent users</div>
                    </div>
                </div>
            </div>
            
            <!-- Service Legend -->
            <div class="section">
                <h2>Service Color Legend</h2>
                <div class="legend">
"""

all_tracked_services = set(service_timelines.keys()) | set(all_services_cpu.keys())
for service in sorted(all_tracked_services):
    color = service_colors.get(service, '#666')
    has_hpa = service in service_timelines
    hpa_indicator = " (HPA enabled)" if has_hpa else ""
    cpu_req = CPU_REQUESTS.get(service, 'unknown')
    html += f"""
                    <div class="legend-item">
                        <div class="legend-color" style="background: {color};"></div>
                        <strong>{service}{hpa_indicator}</strong>
                        <span style="color: #999; font-size: 0.9em;">({cpu_req}m request)</span>
                    </div>
"""

html += """
                </div>
            </div>
            
            <!-- Main Charts -->
            <div class="section">
                <h2>1. Pod Autoscaling Over Time (All Services)</h2>
                <p style="color: #666; margin-bottom: 20px;">Shows how many pods each service scaled to during the load test</p>
                <div class="chart-container">
                    <canvas id="podScalingChart"></canvas>
                </div>
            </div>
            
            <div class="section">
                <h2>2. CPU Utilization Per Service (% of Request)</h2>
                <p style="color: #666; margin-bottom: 20px;">CPU usage as percentage of requested resources - shows how efficiently each service uses its allocated CPU</p>
                <div class="threshold-box">
                    <div class="threshold-item">
                        <span style="color: #48bb78;">● 0-50%: Low utilization</span>
                    </div>
                    <div class="threshold-item">
                        <span style="color: #ed8936;">● 50-75%: Moderate load</span>
                    </div>
                    <div class="threshold-item">
                        <span style="color: #f56565;">● 75-100%: High (triggers HPA)</span>
                    </div>
                    <div class="threshold-item">
                        <span style="color: #e53e3e;">● >100%: Over-limit (throttled)</span>
                    </div>
                </div>
                <div class="chart-container">
                    <canvas id="cpuUtilizationChart"></canvas>
                </div>
            </div>
            
            <div class="section">
                <h2>3. Virtual Users Load Profile</h2>
                <p style="color: #666; margin-bottom: 20px;">Number of concurrent users hitting the system (from k6 test stages)</p>
                <div class="chart-container" style="height: 350px;">
                    <canvas id="vusChart"></canvas>
                </div>
            </div>
            
            <!-- Detailed Tables -->
            <div class="section">
                <h2>Scaling Events by Service</h2>
"""

# Generate per-service scaling tables
for service in sorted(service_timelines.keys()):
    timeline = service_timelines[service]
    if len(timeline) == 0:
        continue
    
    color = service_colors.get(service, '#666')
    min_replicas = min(t['replicas'] for t in timeline)
    max_replicas = max(t['replicas'] for t in timeline)
    scaling_events = sum(1 for i in range(1, len(timeline)) if timeline[i]['replicas'] != timeline[i-1]['replicas'])
    avg_cpu = sum(t['cpu'] for t in timeline) / len(timeline)
    
    html += f"""
                <h3 style="color: {color}; margin-top: 30px;">{service}</h3>
                <p style="color: #666;">Scaled from {min_replicas} to {max_replicas} pods | {scaling_events} scaling events | Avg CPU: {avg_cpu:.0f}%</p>
                <table>
                    <tr>
                        <th>Time</th>
                        <th>Current Replicas</th>
                        <th>Desired Replicas</th>
                        <th>CPU %</th>
                        <th>Event</th>
                    </tr>
"""
    
    prev_replicas = 0
    display_timeline = timeline[::max(1, len(timeline)//30)]
    
    for t in display_timeline:
        time_offset = t['timestamp'] - timeline[0]['timestamp']
        minutes = time_offset // 60
        seconds = time_offset % 60
        
        if t['replicas'] > prev_replicas:
            event = '<span class="scale-up">▲ Scaled Up</span>'
        elif t['replicas'] < prev_replicas:
            event = '<span class="scale-down">▼ Scaled Down</span>'
        else:
            event = '— Stable'
        
        html += f"""
                    <tr>
                        <td>{minutes}m {seconds}s</td>
                        <td>{t['replicas']}</td>
                        <td>{t['desired']}</td>
                        <td>{t['cpu']}%</td>
                        <td>{event}</td>
                    </tr>
"""
        prev_replicas = t['replicas']
    
    html += """
                </table>
"""

html += """
            </div>
        </div>
    </div>
    
    <script>
        // Chart 1: Pod Scaling Over Time
        new Chart(document.getElementById('podScalingChart'), {
            type: 'line',
            data: {
                labels: """ + str(time_labels) + """,
                datasets: [
"""

for service in sorted(service_timelines.keys()):
    timeline = service_timelines[service]
    color = service_colors.get(service, '#666')
    replica_data = [t['replicas'] for t in timeline]
    
    html += f"""
                    {{
                        label: '{service}',
                        data: {replica_data},
                        borderColor: '{color}',
                        backgroundColor: '{color.replace("rgb", "rgba").replace(")", ", 0.1)")}',
                        fill: false,
                        stepped: true,
                        borderWidth: 3,
                        tension: 0
                    }},
"""

html += """
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                scales: {
                    y: {
                        beginAtZero: true,
                        title: { display: true, text: 'Number of Pods', font: { size: 14 } },
                        ticks: { stepSize: 1 }
                    },
                    x: {
                        title: { display: true, text: 'Time', font: { size: 14 } }
                    }
                },
                plugins: {
                    title: { 
                        display: true, 
                        text: 'Pod Autoscaling Across All Microservices',
                        font: { size: 16 }
                    },
                    legend: {
                        display: true,
                        position: 'top'
                    }
                }
            }
        });
        
        // Chart 2: CPU Utilization as PERCENTAGE
        new Chart(document.getElementById('cpuUtilizationChart'), {
            type: 'line',
            data: {
                labels: """ + str(time_labels) + """,
                datasets: [
"""

# Use PERCENTAGE data instead of millicores
for service in sorted(all_services_cpu.keys()):
    timeline = all_services_cpu[service]
    color = service_colors.get(service, '#666')
    cpu_data = [round(t['avg_cpu_percent'], 1) for t in timeline]  # USE PERCENTAGE
    
    html += f"""
                    {{
                        label: '{service}',
                        data: {cpu_data},
                        borderColor: '{color}',
                        backgroundColor: '{color.replace("rgb", "rgba").replace(")", ", 0.1)")}',
                        fill: false,
                        borderWidth: 2
                    }},
"""

html += """
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 150,
                        title: { display: true, text: 'CPU Usage (% of Request)', font: { size: 14 } },
                        ticks: {
                            callback: function(value) {
                                return value + '%';
                            }
                        },
                        grid: {
                            color: function(context) {
                                if (context.tick.value === 75) return 'rgba(255, 159, 64, 0.4)';
                                if (context.tick.value === 100) return 'rgba(255, 99, 132, 0.4)';
                                return 'rgba(0, 0, 0, 0.1)';
                            },
                            lineWidth: function(context) {
                                if (context.tick.value === 75 || context.tick.value === 100) return 2;
                                return 1;
                            }
                        }
                    },
                    x: {
                        title: { display: true, text: 'Time', font: { size: 14 } }
                    }
                },
                plugins: {
                    title: { 
                        display: true, 
                        text: 'CPU Utilization (% of Requested Resources)',
                        font: { size: 16 }
                    },
                    subtitle: {
                        display: true,
                        text: '75% = HPA threshold | 100% = CPU request limit',
                        font: { size: 12, style: 'italic' },
                        color: '#666',
                        padding: { bottom: 10 }
                    },
                    legend: {
                        display: true,
                        position: 'top'
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                let label = context.dataset.label || '';
                                if (label) {
                                    label += ': ';
                                }
                                label += context.parsed.y.toFixed(1) + '%';
                                return label;
                            }
                        }
                    }
                }
            }
        });
        
        // Chart 3: Virtual Users
        new Chart(document.getElementById('vusChart'), {
            type: 'line',
            data: {
                labels: ['0s', '30s', '2m30s', '5m30s', '6m30s'],
                datasets: [{
                    label: 'Virtual Users',
                    data: [0, 50, 100, 125, 0],
                    borderColor: 'rgb(255, 99, 132)',
                    backgroundColor: 'rgba(255, 99, 132, 0.2)',
                    fill: true,
                    borderWidth: 3,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        title: { display: true, text: 'Concurrent Users', font: { size: 14 } }
                    },
                    x: {
                        title: { display: true, text: 'Test Duration', font: { size: 14 } }
                    }
                },
                plugins: {
                    title: { 
                        display: true, 
                        text: 'Load Test Profile (k6 Virtual Users)',
                        font: { size: 16 }
                    },
                    legend: {
                        display: true,
                        position: 'top'
                    }
                }
            }
        });
    </script>
</body>
</html>
"""

with open('per-service-report.html', 'w') as f:
    f.write(html)

print(f"\n✅ Per-service report generated: per-service-report.html")
print(f"   Services with HPA: {len(service_timelines)}")
print(f"   Services tracked (CPU): {len(all_services_cpu)}")
print(f"   Showing CPU as PERCENTAGE of requested resources")
print(f"   Total data points: {sum(len(t) for t in all_services_cpu.values())}")

PYTHON_SCRIPT

echo ""
echo "=========================================="
echo "Test Complete!"
echo "=========================================="
echo ""
echo "Reports generated in: $OUTPUT_DIR/"
echo ""
echo "  1. summary.html                 - k6 built-in report"
echo "  2. summary.json                 - k6 raw data"
echo "  3. per-service-report.html      - ENHANCED: CPU as % of request"
echo "  4. k6-output.log                - Full test output"
echo "  5. initial-state.txt            - Pre-test K8s state"
echo "  6. final-state.txt              - Post-test K8s state"
echo "  7. hpa-*.json                   - HPA snapshots (every 5s)"
echo "  8. pods-*.json                  - Pod snapshots"
echo "  9. metrics-*.txt                - Resource usage snapshots"
echo ""
echo "✅ CPU now shown as PERCENTAGE of requested resources"
echo "   75% threshold line = HPA trigger point"
echo "   100% line = CPU request limit"
echo ""
echo "=========================================="
echo ""

# Open reports
read -p "Open enhanced per-service report in browser? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    open "$OUTPUT_DIR/per-service-report.html" || xdg-open "$OUTPUT_DIR/per-service-report.html" || echo "Please open $OUTPUT_DIR/per-service-report.html manually"
fi