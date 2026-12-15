# VPS deployment — deferred

The owner requested local Windows development first. No VPS resources, services,
restart tasks, cloud deployment or costs have been incurred by this project.
Do not deploy this milestone unattended.

Later requirements: supported Windows x64, compatible Python/MT5, enough resources
for the terminal and datasets (initial planning estimate 2 vCPU / 4 GB RAM / 40 GB
SSD; measure actual workload), reliable network, restricted remote access, encrypted
backups, time synchronization, least privilege and monitored process restart.
MT5 desktop-session behaviour after reboot/logout must be tested; a generic service
wrapper alone does not prove terminal availability.

Indicative budget only: USD 15–50/month for a small Windows VPS, potentially more
for Windows licensing, storage and backups. This is not a researched provider quote
or an NGN price. Local development requires no VPS subscription. Obtain current
quotes and validate terminal persistence before any purchase.

A service/task installer, restart policy, recovery exercises, scheduled backups and
real deployment/startup instructions will be delivered later, not invented here.
