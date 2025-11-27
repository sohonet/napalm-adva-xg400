Value ConnectionName (\S+)
Value UserLabel (.*)
Value List TpList (1/1/p\d+/(?:fp|mgmt)-\d+)

Start
  ^\s+connection-name:\s+${ConnectionName} -> Continue.Record
  ^\s+user-label:\s+${UserLabel}
  ^\s+\d+:\s+${TpList}
