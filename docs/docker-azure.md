# AuraMeme on Azure

The v1.1.0 showcase runs on demand in one Azure for Students VM in East Asia. It can be offline when the VM is deallocated. [Live Demo](https://aurameme-showcase-v110.eastasia.cloudapp.azure.com)

## Start and stop

Open `azure.bat` from the Windows repository after authenticating the Azure CLI with the authorized subscription. Option **1** starts the VM and waits for HTTPS readiness. Option **2** asks for confirmation, stops the stack and PostgreSQL gracefully, then verifies that Azure reports `PowerState/deallocated`. Option **3** checks the power state. Options **4** and **5** open the website and portal.

Deallocated VMs stop incurring compute charges. The 64 GiB SSD and static IPv4 remain allocated. Review the credit balance, expiration date and usage in Azure Education and Cost Management. Keep the credit spending limit enabled. Six compute hours per day was estimated at USD 17.92 per month including disk and IP, before disk transactions or billable egress. Keep runtime within the approved on-demand window. [Azure VM billing](https://learn.microsoft.com/en-us/azure/virtual-machines/states-billing)

## Runtime and network

- Ubuntu Server 24.04 LTS, `Standard_B2als_v2` with 2 vCPUs and 4 GiB RAM, Standard SSD LRS and static IPv4. Build or export the release's pinned images on the PC and verify SHA-256 after transfer.
- The reviewed `compose.production.yaml` and VM-specific override publish Nginx on port 443. Port 80 serves the ACME challenge and redirects normal requests to HTTPS. The NSG limits SSH to the operator's IPv4 /32. PostgreSQL, FastAPI and monitoring have no public listener.
- `aurameme.service` starts the guarded production stack after Docker. `systemctl status aurameme.service` and `sudo aurameme-compose ps` show runtime state. `/health` checks liveness and `/ready` checks database and migration state.
- Certbot runs via its timer while the VM is on. On renewal the deploy hook updates the restricted TLS files and recreates the frontend. Check `sudo certbot certificates`, `systemctl list-timers certbot.timer` and `sudo certbot renew --dry-run`. For a VM that has been deallocated for an extended period, check and renew the certificate before sharing the demo URL.

## Showcase and recovery

The public deployment uses a filtered logical copy. It retains approved profiles, posts, relationships and progression. It includes five reviewed catalog assets. It uses substitute display without media for posts whose files lacked publication evidence. Historical entries for restricted inventory remain inactive and stripped of original metadata. Appearance and custom reactions linked to restricted assets are omitted or fall back to a standard reaction. Private identities, sessions, passwords and payment data are excluded. Founder credentials are separate from the disabled showcase identities.

When preparing a backup, stop application writes, take a PostgreSQL custom-format dump and archive media and catalog together, then restart the application. Verify SHA-256 and perform a restore to a database and storage isolated from the live target. Preserve role grants separately. Use new Alpine storage for any future Debian to Alpine restore. Keep another encrypted copy off the VM before deleting infrastructure. [Release recovery notes](releases/v1.1.0.md)

To retire the demo, verify the latest off-VM restore, check the subscription and list every resource in the dedicated group. Deallocate first. Delete the dedicated group only after an authorized cleanup and confirm that its disk and IP are gone in Cost Management. The launcher has no resource deletion action.