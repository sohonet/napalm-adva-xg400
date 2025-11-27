Value Interface (1/1/p\d+/(?:fp|mgmt)-\d+)
Value AdminState (\S+)
Value OperationState (\S+)
Value UserLabel (\S+)

Start
  ^${Interface}\s+${AdminState}\s+${OperationState}\s+${UserLabel} -> Record
