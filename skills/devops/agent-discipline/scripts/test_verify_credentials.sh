#!/bin/bash
# Quick test of verify_credentials.py
chmod +x /home/mentoria/.hermes/skills/devops/agent-discipline/scripts/verify_credentials.py
python3 /home/mentoria/.hermes/skills/devops/agent-discipline/scripts/verify_credentials.py \
    --db /home/jesuserondon/automatizacion-ebooks/prisma/ebooks.db \
    --server http://localhost:3005 \
    --email test-master-int@tms-test.com \
    --password 'MasterPass123!'
