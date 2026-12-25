# data/raw/

Contains the PV fault diagnostic dataset used for training:

- `pv_lifecycle_prototype-v7.csv`: 26,239 snapshot observations with columns `Voltage`, `Current`, `Temperature`, `Irradiance`, `Power`, `Efficiency`, `Fault_Type` (`Degradation`, `Normal`, `Open Circuit`, `Shading`, `Short Circuit`), and predefined `Split` (`train`: 18,617, `validation`: 3,943, `test`: 3,679).

Prepare the standardized training CSV with:

```bash
python scripts/prepare_pv_dataset.py
```
