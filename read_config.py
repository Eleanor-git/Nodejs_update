from dataclasses import dataclass
from pathlib import Path
import yaml
from typing import Optional
import os


@dataclass
class Config:
    # Environment
    sysenv: str

    # Node Information
    node_new_version: str
    updating_node_tar: str
    sha256: str
    current_node_version: str

    # Paths
    base_path: Path
    app_path: Path
    backup_path: Path
    dev_ag_node_path: Path

    # Feature Flags
    copy_sentry: bool
    copy_pm2: bool
    copy_forever: bool
    create_softlink: bool
    update_bashrc: bool

    # service start/stop Flags
    start_pm2: bool
    enable_pm2: bool

    # Deprecating
    start_forever: bool = False
    softlink_path: Optional[Path] = None

    def _validate_required_fields(self):
        required_fields = {
            "sysenv": self.sysenv,
            "node_new_version": self.node_new_version,
            "updating_node_tar": self.updating_node_tar,
            "sha256": self.sha256,  # can also be optional in the future
            "current_node_version": self.current_node_version,
            "base_path": self.base_path,
            "app_path": self.app_path,
            "backup_path": self.backup_path,
            "copy_sentry": self.copy_sentry,
            "copy_pm2": self.copy_pm2,
            "copy_forever": self.copy_forever,
            "create_softlink": self.create_softlink,
            "update_bashrc": self.update_bashrc,
            "start_pm2": self.start_pm2,
            "enable_pm2": self.enable_pm2
        }

        for name, value in required_fields.items():
            if value in (None, ""):
                raise ValueError(
                    f"[var] {name} is not configured"
                )

    def _validate_bool_fields(self):

        bool_fields = [
            "copy_sentry",
            "copy_pm2",
            "copy_forever",
            "create_softlink",
            "update_bashrc",
            "start_pm2",
            "enable_pm2",
            "start_forever"
        ]

        for field in bool_fields:
            value = getattr(self, field)

            if not isinstance(value, bool):
                raise ValueError(
                    f"[var] \"{field}\" should be bool"
                )

    def _validate_sys_env(self):
        valid_envs = ["sit", "uat", "prod"]

        if self.sysenv not in valid_envs:
            raise ValueError(
                f"[var]Invalid sysenv:[{self.sysenv}]. Valid sysenvs are: {valid_envs}"
            )

    def _validate_softlink(self):
        if self.create_softlink:
            if self.softlink_path is None:
                raise ValueError(
                    f"[var] \"softlink_path\" is not configured"
                )

    def _validate_dev_ag(self):
        if 'dev-ag' in os.uname()[1]:
            if self.dev_ag_node_path in (None, ""):
                raise ValueError(
                    f"[var] dev_ag_node_path is not configured"
                )

    def validate(self):

        self._validate_required_fields()
        self._validate_bool_fields()
        self._validate_sys_env()
        self._validate_softlink()
        self._validate_dev_ag()

    def turn_to_path(self):

        self.base_path = Path(self.base_path)
        self.app_path = Path(self.app_path)
        self.backup_path = Path(self.backup_path)
        if self.softlink_path:
            self.softlink_path = Path(self.softlink_path)
        if self.dev_ag_node_path:
            self.dev_ag_node_path = Path(self.dev_ag_node_path)


def load_config(config_file: str) -> Config:
    with open(config_file, "r") as f:
        data = yaml.safe_load(f)

    # Initiate an object - cfg
    cfg = Config(
        sysenv=data["sysenv"],
        node_new_version=data["node_new_version"],
        updating_node_tar=data["updating_node_tar"],
        sha256=data["sha256"],
        current_node_version=data["current_node_version"],

        base_path=data["base_path"],
        app_path=data["app_path"],
        backup_path=data.get("backup_path") or "/APData/node_backup",

        copy_sentry=data["copy_sentry"],
        copy_pm2=data["copy_pm2"],
        copy_forever=data["copy_forever"],
        create_softlink=data["create_softlink"],
        update_bashrc=data["update_bashrc"],

        start_pm2=data["start_pm2"],
        enable_pm2=data["enable_pm2"],

        start_forever=data.get("start_forever") or False,
        softlink_path=data.get("softlink_path") or None,
        dev_ag_node_path=data.get("dev_ag_node_path") or None

    )

    cfg.validate()
    cfg.turn_to_path()

    return cfg

# # For Debugging
# if __name__ == "__main__":
#     try:
#         cfg = load_config('config.yaml')
#         print(cfg.base_path)
#     except KeyError as e:
#         print(f"[KeyError] {e}")
#     except Exception as e:
#         print("Error")
#         print(f"Exception: {e}")
