from flask import Flask, jsonify, render_template
import boto3
from decimal import Decimal
from datetime import datetime
from collections import defaultdict
from flask_cors import CORS
import traceback

app = Flask(__name__)
CORS(app)

# DynamoDB setup (region and table name must match your environment)
dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
table = dynamodb.Table('authentication_log')


def fetch_logs():
    try:
        response = table.scan()
        items = response.get('Items', [])
    except Exception as e:
        print("Error fetching from DynamoDB:", e)
        traceback.print_exc()
        items = []

    safe_items = []
    for item in items:
        # Normalize and avoid key errors
        result = item.get('result', 'Unmatched')
        ts = item.get('timestamp', '')
        try:
            if isinstance(ts, Decimal):
                ts = int(ts)
            if isinstance(ts, (int, float)):
                ts = datetime.utcfromtimestamp(int(ts)).strftime('%Y-%m-%d %H:%M:%S')
            # if it's already a string assume okay
        except Exception:
            ts = str(item.get('timestamp', ''))

        safe_items.append({
            'logId': item.get('logId', 'N/A'),
            'result': result,
            'timestamp': ts,
            # include other fields if needed, e.g., image_url
            'image_url': item.get('image_url', '')
        })
    return safe_items


@app.route('/api/logs')
def get_logs():
    logs = fetch_logs()
    return jsonify(logs)


@app.route('/')
def dashboard():
    try:
        items = fetch_logs()
        matched = sum(1 for i in items if i.get('result', '').lower() == 'matched')
        unmatched = sum(1 for i in items if i.get('result', '').lower() != 'matched')
        total = matched + unmatched

        # Build matches over time (by date)
        match_over_time = defaultdict(int)
        for i in items:
            if i.get('result', '').lower() == 'matched':
                date_part = i.get('timestamp', '').split(' ')[0]
                if date_part:
                    match_over_time[date_part] += 1

        sorted_dates = sorted(match_over_time.keys())
        chart_labels = sorted_dates
        chart_values = [match_over_time[d] for d in sorted_dates]

        recent_logs = sorted(items, key=lambda x: x.get('timestamp', ''), reverse=True)[:5]

        return render_template(
            'dashboard.html',
            total=total,
            matched=matched,
            unmatched=unmatched,
            chart_labels=chart_labels,
            chart_values=chart_values,
            recent_logs=recent_logs
        )
    except Exception as e:
        print("Error in dashboard route:", e)
        traceback.print_exc()
        return "Internal server error. Check logs.", 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
