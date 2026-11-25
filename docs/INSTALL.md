# Installation

We provide setup files for users with no Python environment experience. If you prefer to have more control over the setup, refer to the **Python environment installation** below.

## Windows quick setup

### Step 1: Download the starter file

Download **[Start_BioOCT.bat](https://github.com/UllmannJonas/BioOCT/blob/main/Start_BioOCT.bat)** from GitHub and save it somewhere you'll find again, e.g. your Desktop.

### Step 2: Execute

Double-click `Start_BioOCT.bat`. A console window will open and set everything up automatically. This can take a few minutes the first time. Once it's done, napari including the BioOCT plugin opens by itself.

After initial setup, executing the same file will start up much faster since setup steps only run once.

You may inspect the file's content by renaming the suffix to ".txt" and opening it via any text editor.

## macOS and Linux quick setup

### Step 1: Download the starter file

Download **[Start_BioOCT.sh](https://github.com/UllmannJonas/BioOCT/blob/main/Start_BioOCT.sh)** from GitHub and save it somewhere you'll find again, e.g. your Downloads folder.

### Step 2: Run it

Open a terminal, change to the folder where you saved the file, then run:

```sh
chmod +x Start_BioOCT.sh
./Start_BioOCT.sh
```

The script sets everything up and starts napari. The first run can take a few minutes; later runs are faster because the environment is already set up. You can also start it with `bash Start_BioOCT.sh` instead of making it executable.

---

## Python environment installation

BioOCT is available on pypi and can be installed in your preferred environment via
```
pip install bio-oct
```
or other packet managers such as `uv`.

Note that `napari` and the QT backend `pyqt6` are not included in `bio-oct` and need to be installed additionally. Further, the `napari-nifti` plugin is recommended for reading NIfTI-files in napari.

---

## Troubleshooting

- **On Windows, error message mentions "os error 5" or "failed to rename file":** this is a [known issue](https://github.com/astral-sh/uv/issues/1491) caused by antivirus software interfering with the setup process. Try temporarily disabling real-time protection and run the file again
- **Any other error:** copy the error message from the console and open an issue [here](https://github.com/UllmannJonas/BioOCT/issues), describing what happened.

For guidance on using the plugin once it's running, see the [User Guide](USAGE.md).