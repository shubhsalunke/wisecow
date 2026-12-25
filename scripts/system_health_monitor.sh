#!/usr/bin/env bash
# System Health Monitoring Script (Problem Statement 2 - Objective 1)
# Monitors CPU usage, memory usage, disk space, and running process count on Linux.
# Logs metrics and emits ALERTs when any metric exceeds its configured threshold.
#
# Exit codes:
#   0 - All metrics within thresholds
#   1 - One or more thresholds exceeded
#   2 - Invalid usage / arguments

set -euo pipefail

CPU_THRESHOLD="${CPU_THRESHOLD:-80}"
MEM_THRESHOLD="${MEM_THRESHOLD:-80}"
DISK_THRESHOLD="${DISK_THRESHOLD:-80}"
PROC_THRESHOLD="${PROC_THRESHOLD:-500}"
DISK_PATH="${DISK_PATH:-/}"
LOG_FILE="${LOG_FILE:-system_health.log}"

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Options:
  --cpu-threshold N    CPU usage alert threshold percentage (default: ${CPU_THRESHOLD})
  --mem-threshold N    Memory usage alert threshold percentage (default: ${MEM_THRESHOLD})
  --disk-threshold N   Disk usage alert threshold percentage (default: ${DISK_THRESHOLD})
  --proc-threshold N   Running process count alert threshold (default: ${PROC_THRESHOLD})
  --disk-path PATH     Filesystem path to check disk usage (default: ${DISK_PATH})
  --log-file PATH      Log file path; use "-" to log only to console (default: ${LOG_FILE})
  -h, --help           Show this help message and exit

Environment variables CPU_THRESHOLD, MEM_THRESHOLD, DISK_THRESHOLD,
PROC_THRESHOLD, DISK_PATH, and LOG_FILE are also supported.
EOF
}

is_uint() {
    [[ "$1" =~ ^[0-9]+$ ]]
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --cpu-threshold)
            [[ $# -ge 2 ]] || { echo "Error: --cpu-threshold requires a value" >&2; exit 2; }
            CPU_THRESHOLD="$2"; shift 2 ;;
        --mem-threshold)
            [[ $# -ge 2 ]] || { echo "Error: --mem-threshold requires a value" >&2; exit 2; }
            MEM_THRESHOLD="$2"; shift 2 ;;
        --disk-threshold)
            [[ $# -ge 2 ]] || { echo "Error: --disk-threshold requires a value" >&2; exit 2; }
            DISK_THRESHOLD="$2"; shift 2 ;;
        --proc-threshold)
            [[ $# -ge 2 ]] || { echo "Error: --proc-threshold requires a value" >&2; exit 2; }
            PROC_THRESHOLD="$2"; shift 2 ;;
        --disk-path)
            [[ $# -ge 2 ]] || { echo "Error: --disk-path requires a value" >&2; exit 2; }
            DISK_PATH="$2"; shift 2 ;;
        --log-file)
            [[ $# -ge 2 ]] || { echo "Error: --log-file requires a value" >&2; exit 2; }
            LOG_FILE="$2"; shift 2 ;;
        -h|--help)
            usage; exit 0 ;;
        *)
            echo "Error: Unknown option '$1'" >&2
            usage >&2
            exit 2 ;;
    esac
done

for pair in \
    "cpu-threshold:${CPU_THRESHOLD}" \
    "mem-threshold:${MEM_THRESHOLD}" \
    "disk-threshold:${DISK_THRESHOLD}"; do
    name="${pair%%:*}"
    val="${pair#*:}"
    if ! is_uint "$val" || (( val > 100 )); then
        echo "Error: --${name} must be an integer between 0 and 100 (got '${val}')" >&2
        exit 2
    fi
done

if ! is_uint "$PROC_THRESHOLD"; then
    echo "Error: --proc-threshold must be a non-negative integer (got '${PROC_THRESHOLD}')" >&2
    exit 2
fi

if [[ ! -e "$DISK_PATH" ]]; then
    echo "Error: --disk-path '${DISK_PATH}' does not exist" >&2
    exit 2
fi

TIMESTAMP="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
ALERTS=0

log_line() {
    local level="$1"
    local message="$2"
    local formatted="[${TIMESTAMP}] [${level}] ${message}"
    if [[ "$level" == "ALERT" ]]; then
        echo "$formatted" >&2
    else
        echo "$formatted"
    fi
    if [[ "$LOG_FILE" != "-" ]]; then
        mkdir -p "$(dirname "$LOG_FILE")"
        echo "$formatted" >> "$LOG_FILE"
    fi
}

# Read CPU usage using a 1-second delta from /proc/stat (integer percentage + decimal).
get_cpu_usage() {
    local _cpu1 user1 nice1 sys1 idle1 iowait1 irq1 softirq1 steal1 _rest1
    local _cpu2 user2 nice2 sys2 idle2 iowait2 irq2 softirq2 steal2 _rest2
    read -r _cpu1 user1 nice1 sys1 idle1 iowait1 irq1 softirq1 steal1 _rest1 < /proc/stat
    sleep 1
    read -r _cpu2 user2 nice2 sys2 idle2 iowait2 irq2 softirq2 steal2 _rest2 < /proc/stat

    local idle_a=$((idle1 + iowait1))
    local idle_b=$((idle2 + iowait2))
    local total_a=$((user1 + nice1 + sys1 + idle1 + iowait1 + irq1 + softirq1 + steal1))
    local total_b=$((user2 + nice2 + sys2 + idle2 + iowait2 + irq2 + softirq2 + steal2))

    local total_delta=$((total_b - total_a))
    local idle_delta=$((idle_b - idle_a))

    if (( total_delta <= 0 )); then
        echo "0.0"
        return
    fi

    awk -v used="$((total_delta - idle_delta))" -v total="$total_delta" \
        'BEGIN { printf "%.1f", (used / total) * 100 }'
}

# Read memory usage from /proc/meminfo using MemAvailable when present.
get_mem_usage() {
    awk '
        /^MemTotal:/     { total = $2 }
        /^MemAvailable:/ { avail = $2; has_avail = 1 }
        /^MemFree:/      { free = $2 }
        /^Buffers:/      { buffers = $2 }
        /^Cached:/       { cached = $2 }
        END {
            if (!has_avail) {
                avail = free + buffers + cached
            }
            if (total <= 0) {
                printf "0.0"
            } else {
                used = total - avail
                printf "%.1f", (used / total) * 100
            }
        }
    ' /proc/meminfo
}

# Read disk usage percentage for target path using POSIX df output.
get_disk_usage() {
    df -P "$DISK_PATH" | awk 'NR==2 { gsub(/%/, "", $5); print $5 }'
}

# Count running/total processes.
get_proc_count() {
    ps -e --no-headers | wc -l | tr -d ' '
}

float_gt() {
    awk -v a="$1" -v b="$2" 'BEGIN { exit !(a > b) }'
}

main() {
    local cpu_usage mem_usage disk_usage proc_count
    cpu_usage="$(get_cpu_usage)"
    mem_usage="$(get_mem_usage)"
    disk_usage="$(get_disk_usage)"
    proc_count="$(get_proc_count)"

    log_line "INFO" "System health check started on host=$(hostname)"

    if float_gt "$cpu_usage" "$CPU_THRESHOLD"; then
        log_line "ALERT" "CPU usage is ${cpu_usage}% (threshold: > ${CPU_THRESHOLD}%)"
        ALERTS=$((ALERTS + 1))
    else
        log_line "OK" "CPU usage: ${cpu_usage}% (threshold: <= ${CPU_THRESHOLD}%)"
    fi

    if float_gt "$mem_usage" "$MEM_THRESHOLD"; then
        log_line "ALERT" "Memory usage is ${mem_usage}% (threshold: > ${MEM_THRESHOLD}%)"
        ALERTS=$((ALERTS + 1))
    else
        log_line "OK" "Memory usage: ${mem_usage}% (threshold: <= ${MEM_THRESHOLD}%)"
    fi

    if (( disk_usage > DISK_THRESHOLD )); then
        log_line "ALERT" "Disk usage on '${DISK_PATH}' is ${disk_usage}% (threshold: > ${DISK_THRESHOLD}%)"
        ALERTS=$((ALERTS + 1))
    else
        log_line "OK" "Disk usage on '${DISK_PATH}': ${disk_usage}% (threshold: <= ${DISK_THRESHOLD}%)"
    fi

    if (( proc_count > PROC_THRESHOLD )); then
        log_line "ALERT" "Running processes: ${proc_count} (threshold: > ${PROC_THRESHOLD})"
        ALERTS=$((ALERTS + 1))
    else
        log_line "OK" "Running processes: ${proc_count} (threshold: <= ${PROC_THRESHOLD})"
    fi

    if (( ALERTS > 0 )); then
        log_line "INFO" "Top 5 processes by CPU/MEM:"
        ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head -n 6 | while IFS= read -r line; do
            log_line "INFO" "  ${line}"
        done
        log_line "ALERT" "Health check completed with ${ALERTS} alert(s)"
        exit 1
    fi

    log_line "OK" "Health check completed: all metrics are healthy"
    exit 0
}

main
