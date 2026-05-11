#!/bin/bash
# Wait for current session to finish sending commands
sleep 3

# Kill main code-server process (PID 107)
kill 107

# Wait for it to die
sleep 2

# Restart code-server with the same arguments
source /etc/profile
/usr/lib/code-server/lib/node /usr/lib/code-server . \
  --auth=none \
  --disable-update-check \
  --disable-telemetry \
  --host=0.0.0.0 \
  --port=8686 \
  --proxy-domain=https://cnb-rn8-1joa1p44r-001.cnb.space \
  --link-protection-trusted-domains=cnb.cool \
  --link-protection-trusted-domains=*.cnb.cool \
  --link-protection-trusted-domains=*.cnb.space \
  --link-protection-trusted-domains=*.cnb.run &
