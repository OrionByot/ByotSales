# ByotSales — Windows 10/11 x64

See ../../WINDOWS-BUILD.md for the verified dependency build workflow and signing status.

Install or update without administrator privileges at %LOCALAPPDATA%\Programs\ByotSales. The lightweight setup downloads the exact release runtime asset and verifies its SHA-256; placing that ZIP next to the installer permits an offline local installation. The full setup includes the same runtime. Optional migration from an older portable app copies selected data and never deletes the source. Close only the application instance in the destination or chosen migration folder; a different portable instance does not prevent a new installation. Desktop and Start menu shortcuts are verified before success is reported.

The uninstall entry preserves databases, preferences and reports. The automation feature needs Edge, Chrome or Brave and authorised credentials stored by Windows. The runtime includes third-party license notices. Windows 7/8 and 32-bit are not supported by this runtime. Own executables are unsigned until an authorised signing workflow is accepted and verified.
