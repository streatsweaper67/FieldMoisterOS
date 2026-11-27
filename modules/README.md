# Optional modules (planned)

The base ISO is intentionally small. Future modules will be separate package lists and install scripts:

- `recon`: network discovery, DNS, TLS, and asset inventory.
- `web-audit`: web application assessment tools.
- `wireless-lab`: wireless auditing tools and compatible adapter guidance.
- `osint`: public-source collection, metadata analysis, and case organization.
- `forensics`: evidence acquisition, disk/filesystem analysis, hashing, and timelines.
- `privacy`: privacy-preserving browsers, Tor integration, and sandboxing.
- `developer`: Python, Rust, Android, Solidity, and blockchain toolchains.

Modules will be opt-in so the default installation remains lightweight. Kali/Parrot repositories will not be mixed directly into the Debian base.
