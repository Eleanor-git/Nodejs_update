import os
import subprocess
from pathlib import Path
from read_config import load_config
import re
from datetime import datetime


def run(cmd, check=True, expected_codes=(0,)):
    print(f"[INFO][CMD] {cmd}")

    result = subprocess.run(
        cmd,
        shell=True,
        text=True,
        capture_output=True
    )

    #    if result.stdout:
    #        print(f"[CMD] [stdout] {result.stdout}")

    if result.stderr:
        print(f"[WARNING][STDERR] {result.stderr.strip()}")

    if check and result.returncode not in expected_codes:
        raise RuntimeError(
            f"[WARNING][CMD][FAILED] {cmd}\n"
            f"Return Code: {result.returncode}"
        )

    return result


def get_version(app, show=False):
    '''
    :param show: print out the version or not? True or False
    :param app: 'node', 'sentry', 'pm2', 'forever'
    :return: : version str
    '''

    if app.lower() not in ['node', 'sentry', 'pm2', 'forever']:
        return "[Error] argument is not in ['node', 'sentry', 'pm2', 'forever']"
    else:
        # Check Node.js version
        if app.lower() == 'node':
            current_node_ver = run("node -p \"process.versions.node\"")
            current_node_ver = current_node_ver.stdout.strip('\n')
            if show:
                print(f"[INFO] Node version: v{current_node_ver}")
            return current_node_ver

        # Check Pm2 version
        if app.lower() == 'pm2':
            pm2_version = run("pm2 --version|tail -1")
            pm2_version = pm2_version.stdout.strip('\n')
            if show:
                print(f"[INFO] PM2 version: {pm2_version}")
            return pm2_version

        # Check Sentry CLI version
        if app.lower() == 'sentry':
            sentry_version = run("sentry-cli --version")
            sentry_version = sentry_version = sentry_version.stdout.strip('\n').split(' ')[1]
            if show:
                print(f"[INFO] Sentry version: {sentry_version}")
            return sentry_version

        # This is temporarily, coz it's going to deprecate
        # Check forever version
        if app.lower() == 'forever':
            forever_version = run("forever --version 2> /dev/null")
            forever_version = forever_version.stdout.strip('\n')[1:]
            if show:
                print(f"[INFO] Forever version: {forever_version}")
            return forever_version
        return None


def pm2_service(action, sysenv=None, app_path=None, js_fname='ecosystem.config.js'):
    """
    Start or Stop pm2 service

    :param sysenv: An element of ['uat', 'sit', 'prod']
    :param action: Bool
    :param app_path: Application path such as "/opt/webapp"
    :param js_fname: *.js or *.cjs. default is 'ecosystem.config.js'
    :return Bool
    """

    if action:
        if sysenv is not None and app_path is not None:
            js_file = os.path.join(app_path, js_fname)
            js_file = Path(js_file)
            if js_file.exists():
                print(f"[INFO] Starting PM2 service in ENV = {sysenv}")
                pm2_start_result = run(f"cd {app_path} && ENV={sysenv} pm2 start {js_fname}")
                pm2_save_result = run(f"pm2 save")

                if pm2_start_result.returncode == 0 and pm2_save_result.returncode == 0:
                    return True
                else:
                    return pm2_start_result.returncode, pm2_save_result.returncode
            else:
                print(f"[WARNING] {js_file} is not found. Thus, pm2 will not start!")
                return False
        else:
            print("[ERROR][ARGV] Missing at least one of arguments!")
            return False

    else:
        print(f"[INFO] Stopping PM2")
        try:
            run("pm2 kill")
        except Exception as e:
            return e
        return True


# Deprecating
def forever_service(action, id=None, uid=None, sysenv=None, next_script_path=None, app_path=None):
    """
    Start or Stop forever service

    :param action: Bool
    :param id: --id  Application name
    :param uid: --uid  Application name_Date
    :param sysenv: ['uat', 'sit', 'prod']
    :param next_script_path: default is 'node_modules/next/dist/bin/next'
                             The absolute dir is: /opt/webapp/node_modules/next/dist/bin/next
                             # next_script_path = /opt/webapp/node_modules/next/dist/bin/next
                             #                   ^^^^^^^^^^^^^
                             #                   {app_path}
    :return: Bool
    :param app_path: Application path such as "/opt/webapp"
    """
    argvs = (sysenv, next_script_path, id, app_path)

    if action:
        if argvs.count(None) == 0:
            print(f"[INFO] Starting forever service in ENV = {sysenv}")

            if sysenv == "prod":
                result = run(f"cd {app_path} && forever start --uid {uid} --id {id} -a {next_script_path} start -p 4001")
            else:
                result = run(f"cd {app_path} && ENV={sysenv} forever start --uid {uid} --id {id} -a {next_script_path} start -p 4000")

            return result.returncode
        else:
            print(f"[ERROR] There is at least a missing argument!")
            return False
    else:
        print(f"[INFO] Stopping forever")
        try:
            run("forever stopall")
        except Exception as e:
            return e
        return True


def pm2_systemctl(new_node_home, enable=True):
    """
    This function is used to register pm2 service's systemctl

    :param new_node_home: A path. e.g. '/opt/node-v22.23.4'
    :param enable: bool; default is True
    :return: str 'enabled' or 'disabled'
    """

    # pm2 service systemctl registration
    print(f"[INFO] pm2 unstartup ing...")
    result = run(f"cd {new_node_home}/bin && eval $(pm2 unstartup|tail -1)")
    if result.returncode == 0:
        print(f"[SUCCEED] pm2 unstartup successfully.")
    else:
        print(f"[FAILD] pm2 unstartup failed.")

    print(f"[INFO] pm2 startup ing...")
    result = run(f"cd {new_node_home}/bin && eval $(pm2 startup|tail -1)")

    if result.returncode == 0:
        print(f"[SUCCEED] pm2 startup successfully.")
    else:
        print(f"[FAILD] pm2 startup failed.")

    # Enabling / Disabling pm2 service
    whoami = run("whoami").stdout.strip('\n')
    service_name = f"pm2-{whoami}.service"
    if enable:
        print(f"[INFO] Enabling {service_name}")
        run(f"sudo systemctl enable {service_name}")
        result = run(f"systemctl is-enabled {service_name}")
        return result.stdout.strip('\n')
    else:
        print(f"[INFO] Disabling {service_name}")
        run(f"sudo systemctl disable {service_name}")
        result = run(f"systemctl is-enabled {service_name}", expected_codes=(1,))
        return result.stdout.strip('\n')


def backup_old_node(base_dir, backup_path, backup_version=None):
    if backup_version not in (None, ""):

        print(f"[INFO] Backing up old node")
        Path(backup_path).mkdir(exist_ok=True)

        run(
            f"cd {base_dir} && "
            f"tar -czf node-v{backup_version}.tar.gz "
            f"node-v{backup_version}"
        )

        run(
            f"mv {base_dir}/node-v{backup_version}.tar.gz "
            f"{backup_path}"
        )

        if Path(f"{backup_path}/node-v{backup_version}.tar.gz").exists():
            print(f"[INFO][Succeed] backup node-v{backup_version} completed")
            return True
        else:
            raise Exception(f"[ERROR][FAILD] backup node-v{backup_version} failed")
    else:
        print(f"[Error]backup_node_node() missing argument 'backup_version'")
        return False


def shasum_check(pkg_path, pkg_name, official_sumkey):
    """
    This function is used to examine the sha256sum of package

    :param pkg_name: Node.js package name (The package is considered as living in the same dir)
    :param official_sumkey: The sha256 sum key from Node.js official website
    :return: Bool
    """
    print("[INFO] Sha256sum checking...")

    pkg_name = os.path.join(pkg_path, pkg_name)

    if Path(pkg_name).exists():
        local_node_tar_sum = run(f"sha256sum {pkg_name}").stdout.split(' ')[0]
        if local_node_tar_sum == official_sumkey:
            print(f"[INFO][Succeed] Sha256sum is correct")
            return True
        else:
            print(f"[Warning] Sha256sum is incorrect")
            print(f"        sha256sum {pkg_name}: {local_node_tar_sum}")
            print(f"        Official shasum: {official_sumkey}")
            return False
    else:
        print(f"[ERROR][FAILED] {pkg_name} does not exist")
        return False


def untar_new_node(untar_path, pkg_name):
    print(f"[INFO] Untar {pkg_name} ing...")

    pkg_name = os.path.join(untar_path, pkg_name)

    if Path(pkg_name).exists():

        if pkg_name[-6:] == 'tar.xz':
            untar_result = run(f"cd {untar_path} && tar -xJf {pkg_name}")
        elif pkg_name[-6:] == 'tar.gz':
            untar_result = run(f"cd {untar_path} && tar -xzf {pkg_name}")
        else:
            return f"[ERROR] {pkg_name} is not either *.tar.xz or *.tar.gz"
        return untar_result.returncode
    else:
        raise Exception(f"[ERROR] {pkg_name} does not exist")


def copy_node_module(old_node_path, new_node_path, module_name='pm2'):
    """
    :param old_node_path: Current Node.js Path (i.e. The Old Node Home)
    :param new_node_path: New Node.js Path
    :param module_name: 'pm2', 'sentry', or 'forever'
    :return: return code
    """

    # if module_name.lower() != 'sentry':
    #     source_lib = os.path.join(current_node_path, 'lib', 'node_modules', module_name)
    # else:
    #     source_lib = os.path.join(current_node_path, 'lib', 'node_modules', '@sentry')

    source_lib = os.path.join(old_node_path, 'lib', 'node_modules', f'*{module_name}*')
    dest_lib_path = os.path.join(new_node_path, 'lib', 'node_modules')

    source_bin = os.path.join(old_node_path, 'bin', f'{module_name}*')
    dest_bin_path = os.path.join(new_node_path, 'bin')

    print(f"[INFO] Copying {module_name} Lib")
    lib_copy_result = run(f"cp -a {source_lib} {dest_lib_path}", expected_codes=(0, 1))

    print(f"[INFO] Copying {module_name} Bin")
    bin_copy_result = run(f"cp -a {source_bin} {dest_bin_path}", expected_codes=(0, 1))

    return lib_copy_result.returncode, bin_copy_result.returncode


def updating_symbolic_links(source_path, dest_path, app=['node', 'npm']):
    '''
    Creating Symbolic Links to dest_path

    :param source_path:
        This is the new Nodejs package path.
        e.g. /opt/node-v22.23.4
    :param dest_path:
        default: '/usr/local/bin'
    :param app:
        data type: list;
        default:['node', 'npm'];
        options: 'node', 'npm', 'pm2', 'sentry', 'forever'
    :return: Bool
    '''

    print(f"[INFO] Updating symbolic links")

    if 'node' in app:
        run(f"sudo ln -sfn {source_path}/bin/node {dest_path}/node")

    if 'npm' in app:
        run(f"sudo ln -sfn {source_path}/bin/npm {dest_path}/npm")

    if 'pm2' in app:
        run(f"sudo ln -sfn {source_path}/bin/pm2 {dest_path}/pm2")

    if 'sentry' in app:
        run(f"sudo ln -sfn {source_path}/bin/sentry-cli {dest_path}/sentry-cli")

    if 'forever' in app:
        run(f"sudo ln -sfn {source_path}/bin/forever {dest_path}/forever")


def backup_bashrc(bashrc):
    """
    Backup ~/.bashrc

    :param bashrc: Path object
    :return: run().returncode
    """

    print(f"[INFO] Backing up {bashrc}...")

    if bashrc.exists():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        bashrc_bak_name = f".bashrc_bk_{timestamp}"
        bashrc_bak = Path(os.path.join(bashrc.parent, bashrc_bak_name))

        result = run(f"cp -a {bashrc} {bashrc_bak}")

        return result.returncode
    else:
        print(f"[INFO] There is no {bashrc} exists. Thus, no need to backup.")
        return 500


# --------------------------------------------------------------------------------

def append_node_block(bashrc, node_version, base_path='/opt'):
    """
    Append the Node.js block (it's path) to the specify path

    :param bashrc_path: bashrc_path Path object e.g. Path(/home/ulabopt/.bashrc)
    :param version: Version string
    :param base_path: Path string
    :return: appended node.js block string
    """

    node_block = f"""

# Nodejs
NODE_VERSION='v{node_version}'
export PATH={base_path}/node-$NODE_VERSION/bin:$PATH
"""
    if bashrc.exists():
        content = bashrc.read_text()
        return content.rstrip() + node_block + "\n"
    else:
        return node_block + "\n"


# --------------------------------------------------------------------------------
# Deprecating

def insert_node_block(bashrc, node_version, has_scl_source, base_path='/opt') -> str:
    node_block = f"""

# Nodejs
NODE_VERSION={node_version}
export PATH={base_path}/node-v$NODE_VERSION/bin:$PATH
"""
    insert_content = bashrc.read_text()
    insert_idx = has_scl_source.start()

    return (
            insert_content[:insert_idx]
            + node_block
            + '\n'
            + insert_content[insert_idx:]
    )


# -----------------------------------------------------------------
def update_bashrc(bashrc, node_version, base_path):
    """
    更新 ~/.bashrc 的 NODE_VERSION
    [標準設定] 未來只保留這一種設定,其他都要拿掉
    # Nodejs
    NODE_VERSION=22.22.0 -> 只把這裡的版號取代成node_version
    export PATH=/opt/node-v$NODE_VERSION/bin:$PATH

    規則：
      1.有 node path 且有 NODE_VERSION [標準版設定] -> 只更新版號
      2. 如果有[scl enable的設定], 如下: -> 把 node_block insert 在 `source scl_source enable rh-nodejs14` 前面
      3. 其他所有可能 -> append 標準設定
    """

    # Backup ~/.bashrc
    backup_return_code = backup_bashrc(bashrc)

    if backup_return_code == 0:

        print(f"[INFO] start updating {bashrc}...")
        org_bashrc_content = bashrc.read_text()

        # 是否有 node path
        has_node_path = re.search(
            # r"^\s*(?:export\s+)?PATH=.*node-.*/bin:\$PATH\s*$",
            # r"^\s*(?:export\s+)?PATH=.*?/node-[^/-]+/bin:.*:\$PATH\s*$",
            r"^\s*(?:export\s+)?PATH=.*?/node-[^/-]+/bin(?::[^:]+)*:\$PATH\s*$",
            org_bashrc_content,
            re.MULTILINE,
        )

        # 是否有 NODE_VERSION
        has_node_version = re.search(
            r"^\s*NODE_VERSION=.*$",
            org_bashrc_content,
            re.MULTILINE,
        )

        # 是否有 scl_source enable
        has_scl_source = re.search(
            r"^#\s*.*Node.*\W*"  # # Add Node.js v14 from RHSCL to my login environment
            r"(source\s*scl_source\s*enable\s*)(.*nodejs\d*)",  # source scl_source enable rh-nodejs14
            org_bashrc_content,
            re.MULTILINE
        )

        # ----------------------------------------------------------------------------------------------

        # Case 1 - 有 node path 且有 NODE_VERSION [標準版設定]
        #           -> 只更新版號
        if has_node_path and has_node_version:

            print("[INFO] Existing NODE_VERSION found, updating version.")

            updated_content = re.sub(
                r"(^\s*NODE_VERSION=).*?$",
                rf"\g<1>v{node_version}",
                org_bashrc_content,
                flags=re.MULTILINE,
            )

        # Case2 - 有[scl enable的設定]
        #           -> 把 node_block insert在該設定的前面
        # 先把Node block的設定放在前面,這樣scl_enable會把新設定蓋掉,等之後確定要使用.bashrc來設定node path的時候,再手動把scl_enable的設定從.bashrc拿掉。

        elif has_scl_source:
            print("[INFO] \"scl_source\" found, inserting node_block in front of it.")
            updated_content = insert_node_block(bashrc, node_version, has_scl_source, base_path)

        # Case3 - Any other scenario
        #         -> Appending the node_block
        else:

            print("[INFO] Standard Node block not found, appending.")
            updated_content = append_node_block(bashrc, node_version, base_path)

        bashrc.write_text(updated_content, encoding="utf-8")

        print("[INFO] Update completed.")
        return True

    elif backup_return_code == 500:
        print(f"[INFO] new {bashrc} is appending.")
        updated_content = append_node_block(bashrc, node_version, base_path)
        bashrc.write_text(updated_content, encoding="utf-8")
        return True

    else:
        print(f"[FAILD] Failed to backup {bashrc}!")
        return backup_return_code


if __name__ == '__main__':
    try:
        cfg = load_config('config.yaml')
        base_path = cfg.base_path
        app_home = cfg.app_path
        app = app_home.name
        bashrc = Path(os.path.join(Path.home(), '.bashrc'))  # ~/.bashrc
        old_node_version = cfg.current_node_version
        node_version = cfg.node_new_version
        old_node_path = os.path.join(base_path, f"node-v{old_node_version}")
        node_pkg_name = cfg.updating_node_tar

        hostname = os.uname()[1]
        print(f"[INFO] Hostname: {hostname}")

        if 'dev-ag' in hostname:
            # 執行dev-agent的換版步驟
            print("[INFO] Commence Node.js update of Dev-Agent Host...")

            dev_ag_node_path = os.path.join(cfg.dev_ag_node_path, node_version)
            dest_dir = Path(os.path.join(dev_ag_node_path, 'x64'))

            print(f"[INFO] dev_ag_node_path = {dev_ag_node_path} ")
            shasum_check(pkg_path=os.getcwd(), pkg_name=node_pkg_name, official_sumkey=cfg.sha256)
            untar_result = untar_new_node(untar_path=os.getcwd(), pkg_name=node_pkg_name)
            print(f"[DEBUG] Untar return code: {untar_result}")

            mkdir_result = run(f"mkdir -p {dev_ag_node_path}")
            if mkdir_result.returncode == 0:
                print(f"[INFO] {dev_ag_node_path} has been created successfully.")

                # Extracting the untared file name
                node_dir_name = run(f"tar -tf {node_pkg_name} | head -1 | cut -d / -f1").stdout.strip('\n')
                print(f"[DEBUG] untared dir name = {node_dir_name}")

                if dest_dir.exists():
                    run(f"mv {dev_ag_node_path}/x64 {dev_ag_node_path}/x64_bak")
                    run(f"mv {node_dir_name} {dev_ag_node_path}/x64")
                else:
                    run(f"mv {node_dir_name} {dev_ag_node_path}/x64")

                run(f"touch {dev_ag_node_path}/x64.complete")
            else:
                print(f"[FAILD] Failed to create {mkdir_result}")
                exit()
        else:
            # 執行除了dev-agent主機之外的其他主機的換版步驟
            print("[DEBUG] This is not a Dev-ag host")
            backup_result = backup_old_node(base_path, cfg.backup_path, backup_version=old_node_version)
            if backup_result:
                shasum_check(pkg_path=os.getcwd(), pkg_name=node_pkg_name, official_sumkey=cfg.sha256)
                untar_new_node(untar_path=os.getcwd(), pkg_name=node_pkg_name)

                # Rename the new node dir name
                print(f"[INFO] Rename {node_pkg_name[:-7]} node-v{node_version}")
                run(f"mv {node_pkg_name[:-7]} node-v{node_version}")

                # Move the dir to the specified base_path
                print(f"[INFO] Moving node-v{node_version} from {os.getcwd()} to {base_path}")

                dest_dir = Path(os.path.join(base_path, f"node-v{node_version}"))

                # For idempotency
                if not dest_dir.exists():
                    run(f"mv node-v{node_version} {base_path}")
                else:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    run(f"mv {dest_dir} {cfg.backup_path}/node-v{node_version}_bak_{timestamp}")
                    run(f"mv node-v{node_version} {base_path}")

                    # Rolled back the symbolic link
                    if cfg.create_softlink:
                        if cfg.create_softlink:
                            apps = ['node', 'npm']
                        if cfg.copy_pm2:
                            apps.append('pm2')
                        if cfg.copy_forever:
                            apps.append('forever')
                        if cfg.copy_sentry:
                            apps.append('sentry')
                        print(f"[DEBUG] apps = {apps}")

                        old_node_path = Path(os.path.join(base_path, f"node-v{old_node_version}"))
                        updating_symbolic_links(old_node_path, cfg.softlink_path, apps)

                    # # Rolled back the bashrc (Seems useless, coz, it works only if a new bash is opened)
                    # # updating bashrc PATH with the "Node.js block"
                    # if cfg.update_bashrc:
                    #     update_bashrc_result = update_bashrc(bashrc, old_node_version, base_path)

                # Stopping pm2 and forever services whatsoever
                pm2_service(action=False)
                forever_service(action=False)

                if cfg.copy_sentry:
                    print("[INFO] Copying sentry-cli lib and binary...")
                    copy_node_module(old_node_path, dest_dir, module_name='sentry')

                if cfg.copy_pm2:
                    print("[INFO] Copying pm2 lib and binary...")
                    copy_node_module(old_node_path, dest_dir, module_name='pm2')

                if cfg.copy_forever:
                    print("[INFO] Copying forever lib and binary...")
                    copy_node_module(old_node_path, dest_dir, module_name='forever')

                # Creating symbolic links of node, npm, pm2, sentry, and forever
                if cfg.create_softlink:
                    apps = ['node', 'npm']
                    if cfg.copy_pm2:
                        apps.append('pm2')
                    if cfg.copy_forever:
                        apps.append('forever')
                    if cfg.copy_sentry:
                        apps.append('sentry')
                    print(f"[DEBUG] apps = {apps}")
                    updating_symbolic_links(dest_dir, cfg.softlink_path, apps)

                # updating bashrc PATH with the "Node.js block"
                if cfg.update_bashrc:
                    update_bashrc_result = update_bashrc(bashrc, node_version, base_path)

                # starting services
                if True in (cfg.start_pm2, cfg.start_forever):
                    print(f"[DEBUG] Starting services ...")

                if cfg.start_pm2:
                    pm2_service(sysenv=cfg.sysenv, action=cfg.start_pm2, app_path=cfg.app_path)

                if cfg.start_forever:
                    print(f"[DEBUG] cfg.start_forever = {cfg.start_forever}")
                    forever_service(action=cfg.start_forever, id=app, uid=f"{app}_{datetime.now().strftime('%Y%m%d')}",
                                    sysenv=cfg.sysenv,
                                    next_script_path='node_modules/next/dist/bin/next', app_path=app_home)

                # pm2 systemctl registration
                if cfg.copy_pm2:
                    # Register pm2 systemctl
                    print(f"[INFO] Registering pm2 systemctl ...")
                    print(pm2_systemctl(dest_dir, enable=cfg.enable_pm2))
            else:
                print(f"[FAILED] Failed to backup {old_node_path}")
                exit()

        print("[INFO] Completed")

    except KeyError as e:
        print(f"[Exception][KeyError] {e} is not configured! check config*.yaml")

    except KeyboardInterrupt as e:
        print(f"[Exception][KeyboardInterrupt]")

    except Exception as e:
        print(f"[Exception]{e}")