Value Name (\S+)
Value MacAddress ([0-9a-f:]+)
Value IpAddress (\S+)

Start
  ^\s+name:\s+${Name} -> Continue.Record
  ^\s+mac-address:\s+${MacAddress}
  ^\s+ip-address/mask:\s+\[1:\s+${IpAddress}\]
