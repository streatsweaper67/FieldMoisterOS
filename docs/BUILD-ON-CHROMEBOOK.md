# Build the FieldMoisterOS ISO from a Chromebook

The recommended first build uses GitHub Actions so the Chromebook does not have to compile the operating system locally.

## 1. Put the source folder in Linux files

Download `FieldMoisterOS-M0-Source.zip` and copy it into the Chromebook Files app's **Linux files** area. In the Linux Terminal, run:

```bash
sudo apt update
sudo apt install -y git gh unzip
mkdir -p ~/projects
cp ~/FieldMoisterOS-M0-Source.zip ~/projects/
cd ~/projects
unzip -o FieldMoisterOS-M0-Source.zip
cd FieldMoisterOS-M0
```

If you copied the ZIP to a different location, adjust only the `cp` source path.

## 2. Authenticate to GitHub

```bash
gh auth login
```

Choose GitHub.com, HTTPS, and the browser/device authentication option. Complete the sign-in in the browser. Never paste an access token into a chat or commit it to this repository.

## 3. Create the repository and upload the source

For a public repository:

```bash
git init
git add .
git commit -m "Initial FieldMoisterOS M0 build"
git branch -M main
gh repo create FieldMoisterOS --public --source=. --remote=origin --push
```

To keep the source private, replace `--public` with `--private`.

## 4. Run the ISO build

The push should automatically start **Build FieldMoisterOS ISO**. Open the new repository on GitHub, select **Actions**, and open the newest run. If it did not start automatically, select the workflow, choose **Run workflow**, and run it on `main`.

Wait for the job to finish successfully. In the completed run's **Artifacts** section, download `FieldMoisterOS-amd64-ISO`. Extract that artifact ZIP; it contains the `.iso` and `SHA256SUMS` files.

## 5. Verify the ISO

In the directory containing the extracted files, run:

```bash
sha256sum -c SHA256SUMS
```

The result should report `OK` for the ISO.

## 6. Flash the USB

Use an 8 GB or larger USB drive (16 GB recommended). Writing the image erases the selected USB drive. Use balenaEtcher or another reputable raw-image writer, choose the `.iso`, select the USB drive, and write it. Boot compatibility depends on the target computer's CPU architecture and firmware. The M0 image targets amd64 PCs; Chromebook booting is not guaranteed.

## Troubleshooting

If the workflow fails, open the failed job in **Actions** and inspect the first red step. Downloading an ISO artifact is possible only after the build succeeds; the source ZIP itself is not a bootable ISO.
