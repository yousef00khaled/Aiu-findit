# AIU FindIt — EC2 EBS Volume Setup Guide

This guide documents the safe manual procedure to identify, format (first time only), mount, and persist the dedicated Amazon EBS volume for PostgreSQL on the AIU FindIt EC2 instance (Amazon Linux 2023).

---

## 1. Purpose of the Separate 20 GB EBS Volume

In `infrastructure/terraform/storage.tf`, AIU FindIt provisions a dedicated, encrypted **20 GiB `gp3` EBS volume** (`aws_ebs_volume.pgdata`) in the same Availability Zone as the EC2 instance (`aws_subnet.public`), separate from the EC2 root volume.

Keeping PostgreSQL data on its own EBS volume ensures that:
- Database records survive Docker container rebuilds, restarts, and application updates.
- Storage can be snapshotted, resized, or reattached independently of the operating system root disk.
- Data at rest is encrypted via EBS encryption (`encrypted = true`).

---

## 2. AWS Nitro Device Naming

In `infrastructure/terraform/compute.tf`, the EBS volume is attached using the AWS API device name `/dev/sdf`.

Because `t3.small` (and other modern EC2 families) run on the **AWS Nitro System**, Linux exposes attached EBS volumes as **NVMe block devices** rather than `/dev/sdf` or `/dev/xvdf`:
- The root OS disk typically appears as `/dev/nvme0n1` (with `/` mounted on a partition such as `nvme0n1p1`).
- The attached 20 GB data volume typically appears as `/dev/nvme1n1`.

**Never assume the device name blindly.** Always inspect the attached disks first with `lsblk`.

---

## 3. Safe Volume Identification

SSH into the EC2 instance and inspect all block devices:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINT
```

Identify the unmounted `20G` disk without a mount point (for example, `nvme1n1`). Set a shell variable for the remaining commands, replacing `/dev/nvme1n1` if your instance assigned a different device name:

```bash
DEVICE="/dev/nvme1n1"
```

Next, check whether a filesystem already exists on that device:

```bash
sudo file -s "$DEVICE"
sudo blkid "$DEVICE"
```

Interpret the output carefully:
- **Brand-new, empty volume:** `file -s` outputs `data` and `blkid` returns no output. Proceed to Section 4.
- **Existing volume with data:** `file -s` reports a filesystem (for example, `Linux rev 1.0 ext4 filesystem data`) and `blkid` returns a `UUID` and `TYPE="ext4"`. **Skip Section 4** and go directly to Section 5.

---

## 4. Format the Volume as ext4 (New Volumes Only)

> **WARNING — DATA LOSS RISK:**
> Running `mkfs` **permanently destroys all data** on the target device.
> Only run this command if you have verified in Section 3 that:
> 1. `$DEVICE` is the unmounted 20 GB data volume (not the root disk), AND
> 2. `sudo file -s "$DEVICE"` returned `data` and `sudo blkid "$DEVICE"` returned nothing.

Format the new volume with `ext4`:

```bash
sudo mkfs -t ext4 "$DEVICE"
```

---

## 5. Mount at `/mnt/pgdata` and Configure Persistent `/etc/fstab`

The EC2 `user_data` bootstrap creates `/mnt/pgdata`, and the commands below ensure it exists and mount the volume:

```bash
sudo mkdir -p /mnt/pgdata
sudo mount "$DEVICE" /mnt/pgdata
df -h /mnt/pgdata
```

Retrieve the filesystem UUID (using UUID instead of `/dev/nvme1n1` ensures the mount still works even if NVMe device numbering changes across reboots):

```bash
UUID=$(sudo blkid -s UUID -o value "$DEVICE")
echo "Detected UUID: $UUID"
```

Verify that `$UUID` is non-empty, back up `/etc/fstab`, and add a persistent entry with the `nofail` option:

```bash
sudo cp /etc/fstab /etc/fstab.bak

grep -q "UUID=$UUID" /etc/fstab || \
  echo "UUID=$UUID /mnt/pgdata ext4 defaults,nofail 0 2" | sudo tee -a /etc/fstab
```

Why `nofail` matters: if the EBS volume is ever detached or unavailable during startup, `nofail` allows Amazon Linux 2023 to finish booting so you can still SSH in and recover instead of hanging at boot.

---

## 6. Verify the Mount Configuration

Before starting Docker Compose, test that `/etc/fstab` mounts `/mnt/pgdata` cleanly:

```bash
sudo umount /mnt/pgdata
sudo mount -a
findmnt /mnt/pgdata
df -h /mnt/pgdata
```

Expected result:
- `sudo mount -a` exits with no errors.
- `findmnt /mnt/pgdata` lists `/mnt/pgdata` backed by your NVMe device (`ext4`).
- `df -h /mnt/pgdata` shows ~20G available on `/mnt/pgdata`.

---

## 7. How Docker Compose Uses `/mnt/pgdata`

In `compose.prod.yaml`, the PostgreSQL `db` service binds the host mount directly into the container:

- **Volume bind mount:** `/mnt/pgdata:/var/lib/postgresql/data`
- **Data directory:** `PGDATA: /var/lib/postgresql/data/pgdata`

Using the `pgdata` subdirectory inside `/mnt/pgdata` is intentional: a freshly formatted `ext4` volume contains a `lost+found/` directory, which would otherwise cause PostgreSQL's initial `initdb` to fail with a non-empty directory error.

Once `/mnt/pgdata` is verified and `backend/.env` is in place, start the production stack from `/opt/aiu-findit`:

```bash
docker compose --env-file ./backend/.env -f compose.prod.yaml up -d --build
docker compose --env-file ./backend/.env -f compose.prod.yaml exec backend alembic upgrade head
```

---

## 8. Troubleshooting Notes

### Mount Failures
- **`mount: /mnt/pgdata: wrong fs type, bad option, bad superblock`:** Confirm the volume was formatted (`sudo blkid "$DEVICE"`). If it is brand new and unformatted, run Section 4.
- **`mount -a` reports a syntax error in `/etc/fstab`:** Restore the backup immediately before rebooting:
  ```bash
  sudo cp /etc/fstab.bak /etc/fstab
  ```
  Then inspect `/etc/fstab` (`cat /etc/fstab`) and re-add the UUID line carefully.
- **`umount: /mnt/pgdata: target is busy`:** Stop the Docker Compose stack before unmounting (`docker compose --env-file ./backend/.env -f compose.prod.yaml down`) and ensure your current shell is not inside `/mnt/pgdata`.
- **Device does not appear in `lsblk`:** Verify in the AWS Console that `aws_volume_attachment.pgdata` shows status **attached** to the EC2 instance in the same Availability Zone.

### Reboot Behavior
- After an EC2 reboot, verify that `/mnt/pgdata` automatically remounted before trusting container data:
  ```bash
  findmnt /mnt/pgdata
  ```
- **Risk if `nofail` triggers while volume is missing:** Because `nofail` lets the system boot even if the EBS volume is detached, Docker (`restart: unless-stopped`) could start PostgreSQL writing into an empty local `/mnt/pgdata` directory on the root disk instead of the EBS volume. Always confirm `findmnt /mnt/pgdata` shows the NVMe EBS device after any maintenance or volume reattachment.
- If the database container was started before `/mnt/pgdata` was mounted, stop the stack (`docker compose --env-file ./backend/.env -f compose.prod.yaml down`), mount the EBS volume, verify `findmnt /mnt/pgdata`, and restart the stack.
