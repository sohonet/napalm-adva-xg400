Value Interface (\S+)
Value CTag (\d+)
Value VlanMembership (.*)

Start
  ^\s+interface:\s+${Interface}
  ^\s+c-tag:\s+${CTag}
  ^\s+vlan-membership:\s+${VlanMembership}
