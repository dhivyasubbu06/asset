import multiprocessing

# Bind address
bind = "0.0.0.0:8000"

# Performance Tuning
# Dynamically calculate workers based on CPU cores
workers = multiprocessing.cpu_count() * 2 + 1
threads = 2
timeout = 120

# Reliability
# Restart workers periodically to prevent memory leaks
max_requests = 1000
max_requests_jitter = 50
keepalive = 5

# Logging
# Log to stdout/stderr so that docker logs can capture it
accesslog = "-"
errorlog = "-"
loglevel = "info"

# Process name
proc_name = "sams_gunicorn"
