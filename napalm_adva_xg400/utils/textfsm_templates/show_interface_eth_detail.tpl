Value Interface (\S+)
Value MacAddress ([0-9a-f:]+)
Value Mtu (\d+)
Value NegotiatedSpeed (\S+)
Value Layer1 (\S+)

Start
  ^\s+interface:\s+${Interface}
  ^\s+mac-address:\s+${MacAddress}
  ^\s+mtu:\s+${Mtu}\s+\S+
  ^\s+negotiated-speed:\s+${NegotiatedSpeed}
  ^\s+layer:\s+\[1:\s+${Layer1}\]
  ^\s+layer:\s+\[ -> Layer

Layer
  ^\s+1:\s+${Layer1}, -> Start
  ^\s+\S+ -> Start
