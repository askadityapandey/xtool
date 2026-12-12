import pathlib
import shutil
import struct
import subprocess
import tempfile
import os

def inspect(path):
    data = path.read_bytes()
    offset = 32
    nsyms = symoff = stroff = indirect_offset = indirect_count = 0
    for _ in range(struct.unpack_from('<I', data, 16)[0]):
        cmd, size = struct.unpack_from('<II', data, offset)
        if cmd == 2:
            symoff, nsyms, stroff = struct.unpack_from('<III', data, offset + 8)
        if cmd == 11:
            indirect_offset, indirect_count = struct.unpack_from('<II', data, offset + 56)
        offset += size
    indices = struct.unpack_from(f'<{indirect_count}I', data, indirect_offset)
    invalid = [i for i in indices if not i & 0xc0000000 and i >= nsyms]
    names = [data[stroff + struct.unpack_from('<I', data, symoff + i * 16)[0]:].split(b'\0', 1)[0].decode() for i in range(nsyms)]
    print(f'{path.name}: symbols={names}', flush=True)
    print(f'{path.name}: nsyms={nsyms} indirect={indices} invalid={invalid}', flush=True)
    return not invalid

with tempfile.TemporaryDirectory() as directory:
    root = pathlib.Path(directory)
    source = root / 'fixture.c'
    source.write_text('extern void imported(void);\nstatic void local(void) { imported(); }\nvoid exported(void) { local(); }\nvoid swift_symbol(void) __asm__("_$sfixture");\nvoid swift_symbol(void) { local(); }\n__attribute__((used, section("__DATA,__objc_imageinfo"))) static unsigned int image_info[] = {0, 5 << 8};\n')
    subprocess.run(['clang', '-target', 'arm64-apple-ios17.0', '-c', '-O0', str(source), '-o', str(root / 'fixture.o')], check=True)
    original = root / 'original'
    linker = shutil.which('ld64.lld') or shutil.which('ld64.lld-18')
    subprocess.run([linker, '-arch', 'arm64', '-dylib', '-platform_version', 'ios', '17.0', '27.0', '-undefined', 'dynamic_lookup', str(root / 'fixture.o'), '-o', str(original)], check=True)
    assert inspect(original)
    strip = root / 'strip'
    tool = os.environ.get('LLVM_OBJCOPY', 'llvm-objcopy-18')
    subprocess.run([tool, '--version'], check=True)
    strip.symlink_to(shutil.which(tool))
    for name, commands in [('combined', [['-x', '-T']]), ('split', [['-x'], ['-T', '-S']])]:
        target = root / name
        shutil.copyfile(original, target)
        for args in commands:
            subprocess.run([str(strip), '-D', *args, str(target)], check=True)
        valid = inspect(target)
        result = subprocess.run([str(strip), '-D', '-S', str(target), '-o', str(root / (name + '.out'))])
        print(f'{name}: subsequent strip status={result.returncode}', flush=True)
        if name == 'split':
            assert valid and result.returncode == 0
