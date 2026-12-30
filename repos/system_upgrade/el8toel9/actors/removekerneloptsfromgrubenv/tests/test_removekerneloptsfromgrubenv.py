from unittest import mock

import pytest

from leapp.libraries.actor import removekerneloptsfromgrubenv
from leapp.libraries.common.testutils import CurrentActorMocked, logger_mocked
from leapp.libraries.stdlib import api, CalledProcessError
from leapp.models import InstalledTargetKernelInfo

KERNEL_INFO = InstalledTargetKernelInfo(
    pkg_nevra='kernel-core-0:5.14.0-1.el9.x86_64',
    uname_r='5.14.0-1.el9.x86_64',
    kernel_img_path='/boot/vmlinuz-5.14.0-1.el9.x86_64',
    initramfs_path='/boot/initramfs-5.14.0-1.el9.img'
)

LIST_CMD = ['grub2-editenv', removekerneloptsfromgrubenv.BIOS_GRUBENV_PATH, 'list']
UNSET_CMD = ['grub2-editenv', removekerneloptsfromgrubenv.BIOS_GRUBENV_PATH, 'unset', 'kernelopts']

GRUBENV_WITH_KERNELOPTS = {'stdout': 'kernelopts=root=/dev/mapper/rhel-root ro crashkernel=1G-4G,192M\n'}
GRUBENV_WITHOUT_KERNELOPTS = {'stdout': 'boot_success=1\n'}


@pytest.fixture
def mocked_run():
    with mock.patch.object(removekerneloptsfromgrubenv, 'run') as m:
        yield m


@pytest.fixture(autouse=True)
def mocked_logger():
    with mock.patch.object(api, 'current_logger', logger_mocked()):
        yield api.current_logger


@pytest.fixture
def mock_actor(monkeypatch):

    def make_mock(msgs, files=(removekerneloptsfromgrubenv.BIOS_GRUBENV_PATH,)):
        monkeypatch.setattr(api, 'current_actor', CurrentActorMocked(msgs=msgs))
        monkeypatch.setattr(removekerneloptsfromgrubenv.os.path, 'isfile',
                            lambda path: path in files)
        return api.current_actor

    return make_mock


def _set_grubenv_content(mocked_run, content):
    mocked_run.side_effect = None
    mocked_run.return_value = content


def test_removes_kernelopts_when_present(mock_actor, mocked_run):
    """kernelopts in grubenv -> unset is called."""
    mock_actor([KERNEL_INFO])
    _set_grubenv_content(mocked_run, GRUBENV_WITH_KERNELOPTS)

    removekerneloptsfromgrubenv.process()

    assert mocked_run.call_args_list[0] == mock.call(LIST_CMD)
    assert mocked_run.call_args_list[1] == mock.call(UNSET_CMD)
    assert len(mocked_run.call_args_list) == 2


def test_skips_when_kernelopts_absent(mock_actor, mocked_run):
    """No kernelopts in grubenv -> nothing is modified."""
    mock_actor([KERNEL_INFO])
    _set_grubenv_content(mocked_run, GRUBENV_WITHOUT_KERNELOPTS)

    removekerneloptsfromgrubenv.process()

    mocked_run.assert_called_once_with(LIST_CMD)


def test_skips_when_no_kernel_info(mock_actor, mocked_run):
    """No InstalledTargetKernelInfo message -> nothing to do."""
    mock_actor([])
    _set_grubenv_content(mocked_run, GRUBENV_WITH_KERNELOPTS)

    removekerneloptsfromgrubenv.process()

    mocked_run.assert_not_called()


def test_skips_when_grubenv_missing(mock_actor, mocked_run):
    """grubenv file does not exist (e.g. s390x) -> nothing to do."""
    mock_actor([KERNEL_INFO], files=())
    _set_grubenv_content(mocked_run, GRUBENV_WITH_KERNELOPTS)

    removekerneloptsfromgrubenv.process()

    mocked_run.assert_not_called()


def test_removes_kernelopts_from_both_grubenv_files(mock_actor, mocked_run):
    """Hybrid BIOS/EFI image with two separate grubenv files -> both cleaned."""
    efi_path = removekerneloptsfromgrubenv.EFI_GRUBENV_PATH
    mock_actor([KERNEL_INFO], files=(removekerneloptsfromgrubenv.BIOS_GRUBENV_PATH, efi_path))
    _set_grubenv_content(mocked_run, GRUBENV_WITH_KERNELOPTS)

    removekerneloptsfromgrubenv.process()

    expected_calls = [
        mock.call(LIST_CMD),
        mock.call(UNSET_CMD),
        mock.call(['grub2-editenv', efi_path, 'list']),
        mock.call(['grub2-editenv', efi_path, 'unset', 'kernelopts']),
    ]
    assert mocked_run.call_args_list == expected_calls


def test_list_failure_is_non_fatal(mock_actor, mocked_run, mocked_logger):
    """grub2-editenv list fails -> warning logged, no unset attempted."""
    mock_actor([KERNEL_INFO])
    mocked_run.side_effect = CalledProcessError(
        message='A Leapp Command Error occurred.',
        command=LIST_CMD,
        result={'signal': None, 'exit_code': 1, 'pid': 0, 'stdout': 'fake', 'stderr': 'fake'}
    )

    removekerneloptsfromgrubenv.process()

    mocked_run.assert_called_once_with(LIST_CMD)
    assert any('Could not list the content' in msg for msg in mocked_logger.warnmsg)


def test_unset_failure_is_non_fatal(mock_actor, mocked_run, mocked_logger):
    """grub2-editenv unset fails -> warning logged, upgrade not inhibited."""
    mock_actor([KERNEL_INFO])

    def run_side_effect(cmd, *args, **kwargs):
        if 'list' in cmd:
            return GRUBENV_WITH_KERNELOPTS
        raise CalledProcessError(
            message='A Leapp Command Error occurred.',
            command=UNSET_CMD,
            result={'signal': None, 'exit_code': 1, 'pid': 0, 'stdout': 'fake', 'stderr': 'fake'}
        )

    mocked_run.side_effect = run_side_effect

    removekerneloptsfromgrubenv.process()

    assert len(mocked_run.call_args_list) == 2
    assert any('Could not remove the obsolete kernelopts' in msg for msg in mocked_logger.warnmsg)


def test_successful_removal_is_logged(mock_actor, mocked_run, mocked_logger):
    """Successful kernelopts removal is logged as info."""
    mock_actor([KERNEL_INFO])
    _set_grubenv_content(mocked_run, GRUBENV_WITH_KERNELOPTS)

    removekerneloptsfromgrubenv.process()

    assert any('Removed the obsolete kernelopts' in msg for msg in mocked_logger.infomsg)
