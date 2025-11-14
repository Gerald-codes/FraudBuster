import json
import sys
from datetime import timedelta

def generate_report(json_file):
    with open(json_file) as f:
        data = json.load(f)
    
    metrics = data['metrics']
    checks = data['root_group']['checks']
    duration_sec = data['state']['testRunDurationMs'] / 1000
    
    print("\n" + "="*70)
    print("K6 LOAD TEST REPORT")
    print("="*70)
    
    # Test Duration
    print(f"\n📊 Test Duration: {timedelta(seconds=int(duration_sec))}")
    print(f"   Virtual Users (max): {metrics['vus_max']['values']['max']}")
    
    # HTTP Requests
    print(f"\n🌐 HTTP Requests:")
    print(f"   Total requests:  {metrics['http_reqs']['values']['count']:,}")
    print(f"   Request rate:    {metrics['http_reqs']['values']['rate']:.2f} req/s")
    print(f"   Failed requests: {metrics['http_req_failed']['values']['passes']} ({metrics['http_req_failed']['values']['rate']*100:.2f}%)")
    
    # Response Times
    req_duration = metrics['http_req_duration']['values']
    print(f"\n⏱️  Response Times (ms):")
    print(f"   Average:  {req_duration['avg']:.2f}")
    print(f"   Median:   {req_duration['med']:.2f}")
    print(f"   p90:      {req_duration['p(90)']:.2f}")
    print(f"   p95:      {req_duration['p(95)']:.2f}")
    print(f"   Max:      {req_duration['max']:.2f}")
    
    # Checks
    print(f"\n✅ Checks:")
    for check in checks:
        total = check['passes'] + check['fails']
        pass_rate = (check['passes'] / total * 100) if total > 0 else 0
        status = "✅" if check['fails'] == 0 else "⚠️"
        print(f"   {status} {check['name']}: {check['passes']}/{total} ({pass_rate:.1f}%)")
    
    # Data Transfer
    data_received = metrics['data_received']['values']['count'] / (1024**2)  # MB
    data_sent = metrics['data_sent']['values']['count'] / 1024  # KB
    print(f"\n📦 Data Transfer:")
    print(f"   Received: {data_received:.2f} MB")
    print(f"   Sent:     {data_sent:.2f} KB")
    
    # Iterations
    print(f"\n🔄 Iterations:")
    print(f"   Total:    {metrics['iterations']['values']['count']:,}")
    print(f"   Rate:     {metrics['iterations']['values']['rate']:.2f} iter/s")
    
    # Thresholds
    http_duration_threshold = metrics['http_req_duration']['thresholds']['p(95)<120000']
    success_threshold = metrics['success_rate']['thresholds']['rate>0.5']
    print(f"\n🎯 Thresholds:")
    print(f"   p95 < 120s:        {'✅ PASS' if http_duration_threshold['ok'] else '❌ FAIL'}")
    print(f"   Success rate > 50%: {'✅ PASS' if success_threshold['ok'] else '❌ FAIL'}")
    
    print("\n" + "="*70 + "\n")

if __name__ == '__main__':
    json_file = sys.argv[1] if len(sys.argv) > 1 else 'results.json'
    generate_report(json_file)
