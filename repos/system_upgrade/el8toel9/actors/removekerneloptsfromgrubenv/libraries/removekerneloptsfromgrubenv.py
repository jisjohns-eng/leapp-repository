import os

from leapp.libraries.stdlib import api, CalledProcessError, run
from leapp.models import InstalledTargetKernelInfo

BIOS_GRUBENV_PATH = '/boot/grub2/grubenv'
EFI_GRUBENV_PATH = '/boot/efi/EFI/redhat/grubenv'


def _kernelopts_in_grubenv(grubenv_path):
    try:
        output = run(['grub2-editenv', grubenv_path, 'list'])
    except (OSError, CalledProcessError) as err:
        api.current_logger().warning(
            'Could not list the content of the {} file: {}'.format(grubenv_path, str(err)))
        return False
    return any(line.startswith('kernelopts=') for line in output['stdout'].splitlines())


def _remove_kernelopts_from_grubenv(grubenv_path):
    try:
        run(['grub2-editenv', grubenv_path, 'unset', 'kernelopts'])
    except (OSError, CalledProcessError) as err:
        api.current_logger().warning(
            'Could not remove the obsolete kernelopts variable from the {} file: {}'.format(grubenv_path, str(err)))
        return
    api.current_logger().info(
        'Removed the obsolete kernelopts variable from the {} file'.format(grubenv_path))


def process():
    kernel_info = next(api.consume(InstalledTargetKernelInfo), None)
    if not kernel_info:
        # The target kernel is not installed (yet), so nothing to clean up.
        return

    # On most systems the BIOS path is a symlink to the EFI file, so it is
    # enough to clean the first found file. However, on hybrid BIOS/EFI
    # images the files can be separate, so handle both when present.
    for grubenv_path in (BIOS_GRUBENV_PATH, EFI_GRUBENV_PATH):
        if not os.path.isfile(grubenv_path):
            continue
        if _kernelopts_in_grubenv(grubenv_path):
            _remove_kernelopts_from_grubenv(grubenv_path)
