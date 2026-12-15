"""The platform layer with fake OS answers (saved command outputs, a fake psutil), plus a real program run."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from conftest import part
from core import platform, programs
from core.errors import ProgramProblem
from core.platform import (GPU_NO_ANSWER, MAC_GPU, NEEDS_ADMIN, NO_NVIDIA_SMI, NOT_SUPPORTED, GpuInfo, Unavailable,
                           process)
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform, parse_ioreg
from core.platform.windows import WindowsPlatform, parse_nvidia_smi

NVIDIA_OUT = 'NVIDIA GeForce RTX 3080, 7, 41, 1843, 10240\n'
NVIDIA_NA = 'NVIDIA GeForce RTX 3080, [N/A], [Not Supported], 1843, 10240\n'
IOREG_OUT = '''+-o AGXAcceleratorG16X  <class AGXAcceleratorG16X, id 0x10000034b, registered, matched, active, busy 0>
    {
      "IOClass" = "AGXAcceleratorG16X"
      "model" = "Apple M5 Pro"
      "gpu-core-count" = 20
      "PerformanceStatistics" = {"In use system memory"=812384256,"Device Utilization %"=12,"Renderer Utilization %"=10}
    }
'''
IOREG_NO_STATS = '''+-o AGXAccelerator  <class AGXAccelerator, id 0x1, registered>
    {
      "model" = "Apple M1"
    }
'''


def runner_saying(code, out):
    calls = []

    def run(args, timeout=10.0):
        calls.append(args)
        return process.Result(code, out, '')
    run.calls = calls
    return run


def test_current_platform_matches_this_computer():
    assert platform.for_system('win32').name == 'windows'
    assert platform.for_system('darwin').name == 'mac'
    assert platform.for_system('linux').name == 'other'


# ----- Windows: nvidia-smi -----

def test_nvidia_smi_output_is_read():
    gpu, = parse_nvidia_smi(NVIDIA_OUT)
    assert gpu == GpuInfo('NVIDIA GeForce RTX 3080', 7.0, 41.0, 1843 * 2**20, 10240 * 2**20)


def test_nvidia_smi_missing_values_are_none():
    gpu, = parse_nvidia_smi(NVIDIA_NA)
    assert gpu.usage is None and gpu.temperature is None and gpu.memory_total == 10240 * 2**20


def test_windows_gpu_through_nvidia_smi(fake_ps):
    run = runner_saying(0, NVIDIA_OUT)
    system = WindowsPlatform(ps=fake_ps, runner=run, which=lambda name: r'C:\Windows\System32\nvidia-smi.exe', env={})
    gpus = system.gpus()
    assert gpus[0].name == 'NVIDIA GeForce RTX 3080'
    assert '--format=csv,noheader,nounits' in run.calls[0]


def test_windows_without_nvidia_smi_is_unavailable(fake_ps, tmp_path):
    system = WindowsPlatform(ps=fake_ps, which=lambda name: None,
                             env={'SystemRoot': str(tmp_path), 'ProgramFiles': str(tmp_path)})
    assert system.gpus() == Unavailable(NO_NVIDIA_SMI)


@pytest.mark.parametrize('answer', ['error', 'bad output', 'too slow'])
def test_windows_gpu_that_does_not_answer(fake_ps, answer):
    def run(args, timeout=10.0):
        if answer == 'too slow':
            raise ProgramProblem('too slow')
        return process.Result(9 if answer == 'error' else 0, 'NVIDIA-SMI has failed' if answer == 'error' else '?', '')
    system = WindowsPlatform(ps=fake_ps, runner=run, which=lambda name: 'nvidia-smi.exe', env={})
    assert system.gpus() == Unavailable(GPU_NO_ANSWER)


def test_windows_finds_nvidia_smi_in_system32_when_not_on_path(fake_ps, tmp_path):
    exe = tmp_path / 'System32' / 'nvidia-smi.exe'
    exe.parent.mkdir()
    exe.write_bytes(b'')
    system = WindowsPlatform(ps=fake_ps, which=lambda name: None, env={'SystemRoot': str(tmp_path)})
    assert system.find_program('nvidia-smi') == exe


def test_programs_folder_comes_first(fake_ps, tmp_path):
    own = tmp_path / 'programs'
    own.mkdir()
    (own / 'nvidia-smi.exe').write_bytes(b'')
    system = WindowsPlatform(ps=fake_ps, which=lambda name: r'C:\elsewhere\nvidia-smi.exe', env={})
    assert system.find_program('nvidia-smi', [own]) == own / 'nvidia-smi.exe'


def test_windows_drives_fixed_and_removable_only(fake_ps):
    fake_ps.parts = [part('C:\\'), part('D:\\', opts='rw,removable'), part('E:\\', fstype='', opts='cdrom'),
                     part('F:\\', opts='rw,fixed'), part('Z:\\', opts='rw,remote')]
    fake_ps.usage = {'C:\\': (100, 40), 'D:\\': (50, 10), 'F:\\': OSError('not ready')}
    disks = WindowsPlatform(ps=fake_ps, env={'SystemDrive': 'C:'}).disks()
    assert [(d.name, d.total, d.free, d.system) for d in disks] == [('C:', 100, 40, True), ('D:', 50, 10, False)]


def test_mac_drives_skip_system_helpers_and_disk_images(fake_ps):
    fake_ps.parts = [part('/', 'apfs', 'ro,local,rootfs'), part('/System/Volumes/Data', 'apfs', 'rw'),
                     part('/System/Volumes/VM', 'apfs', 'rw'), part('/Volumes/Backup', 'apfs', 'rw,local'),
                     part('/Volumes/Installer', 'hfs', 'ro,local')]
    fake_ps.usage = {'/': (1000, 600), '/Volumes/Backup': (2000, 100)}
    disks = MacPlatform(ps=fake_ps, home=Path('/Users/me')).disks()
    assert [(d.name, d.system) for d in disks] == [('Macintosh HD', True), ('Backup', False)]


# ----- Mac: ioreg -----

def test_ioreg_output_is_read():
    gpu, = parse_ioreg(IOREG_OUT)
    assert gpu.name == 'Apple M5 Pro' and gpu.usage == 12.0 and gpu.temperature is None


def test_mac_gpu(fake_ps):
    system = MacPlatform(ps=fake_ps, runner=runner_saying(0, IOREG_OUT), which=lambda name: '/usr/sbin/ioreg')
    assert system.gpus()[0].usage == 12.0


@pytest.mark.parametrize('out', [IOREG_NO_STATS, ''])
def test_mac_without_gpu_numbers_says_not_available(fake_ps, out):
    system = MacPlatform(ps=fake_ps, runner=runner_saying(0, out), which=lambda name: '/usr/sbin/ioreg')
    assert system.gpus() == Unavailable(MAC_GPU)


# ----- shared numbers -----

def test_memory_cpu_and_temperature(fake_ps):
    fake_ps.cpu = [37.5]
    system = BasePlatform(ps=fake_ps)
    assert system.cpu_percent() == 37.5 and system.cpu_count() == 8
    assert system.memory().total == 16 * 2**30
    assert system.cpu_temperature() == Unavailable(NEEDS_ADMIN)
    assert system.gpus() == Unavailable(NOT_SUPPORTED)


def test_network_totals_leave_out_loopback(fake_ps):
    totals = BasePlatform(ps=fake_ps).net_totals()
    assert (totals.sent, totals.received, totals.connected) == (1000, 2000, True)


def test_not_connected_when_only_loopback_is_up(fake_ps):
    fake_ps.up = {'Ethernet': False, 'Wi-Fi': False, 'lo0': True}
    assert BasePlatform(ps=fake_ps).net_totals().connected is False


@pytest.mark.parametrize('name, loopback', [('lo', True), ('lo0', True), ('Loopback Pseudo-Interface 1', True),
                                            ('Local Area Connection', False), ('Ethernet', False)])
def test_loopback_names(name, loopback):
    assert BasePlatform.is_loopback(name) is loopback


# ----- helper programs -----

def test_program_check_lists_only_this_computers_programs(fake_ps):
    windows = WindowsPlatform(ps=fake_ps, which=lambda name: r'C:\Windows\System32\nvidia-smi.exe'
                              if name == 'nvidia-smi' else None, env={})
    states = programs.check(windows)
    assert [s.program.id for s in states] == ['nvidia-smi', 'librespeed-cli']
    assert states[0].found and not states[1].found
    assert states[0].purpose and states[0].where_from and states[1].purpose and states[1].where_from
    assert [s.program.id for s in programs.to_install(windows)] == ['librespeed-cli']   # nvidia-smi: never installed
    mac = programs.check(MacPlatform(ps=fake_ps, which=lambda name: None))
    assert [s.program.id for s in mac] == ['librespeed-cli', 'smartctl'] and [s.program.id for s in programs.to_install(
        MacPlatform(ps=fake_ps, which=lambda name: None))] == ['librespeed-cli']


def test_a_program_in_the_apps_own_folder_is_found_first(fake_ps, tmp_path):
    from core import paths
    paths.programs_dir().mkdir(parents=True)
    (paths.programs_dir() / 'librespeed-cli.exe').write_bytes(b'x')
    windows = WindowsPlatform(ps=fake_ps, which=lambda name: None, env={})
    assert windows.program_path('librespeed-cli') == paths.programs_dir() / 'librespeed-cli.exe'
    assert programs.to_install(windows) == []


# ----- starting programs (real) -----

def test_run_a_real_program():
    result = process.run([sys.executable, '-c', 'print("hello")'])
    assert result.code == 0 and result.out.strip() == 'hello'


def test_missing_program_is_a_plain_problem():
    with pytest.raises(ProgramProblem, match='Could not start'):
        process.run([str(Path('no-such-program-here.exe'))])


def test_too_slow_program_is_stopped():
    with pytest.raises(ProgramProblem, match='longer than'):
        process.run([sys.executable, '-c', 'import time; time.sleep(10)'], timeout=0.5)


def test_stream_reports_lines():
    lines = []
    code = process.stream([sys.executable, '-c', 'print("a"); print("b")'], on_stdout=lines.append)
    assert code == 0 and lines == ['a', 'b']
