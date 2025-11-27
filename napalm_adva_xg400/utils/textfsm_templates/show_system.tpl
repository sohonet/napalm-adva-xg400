Value Hostname (\S+)
Value Model (.*)
Value UptimeDays (\d+)
Value UptimeHours (\d+)
Value UptimeMinutes (\d+)
Value UptimeSeconds (\d+)

Start
  ^\s+node-name:\s+${Hostname}\s*$$
  ^\s+node-type:\s+${Model}\s*$$
  ^\s+sys-uptime:\s+up\s+${UptimeDays}\s+days,\s+${UptimeHours}:${UptimeMinutes}:${UptimeSeconds}\.?\d* -> Record
