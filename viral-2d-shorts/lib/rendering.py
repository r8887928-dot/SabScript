# Рендер кадров по одному (можно продолжить после обрыва) и сборка MP4 со звуком.
import bpy, os, subprocess


def render_frames(frames, outdir, before=None):
    sc = bpy.context.scene; os.makedirs(outdir, exist_ok=True)
    for f in frames:
        path = os.path.join(outdir, f'f{f:04d}.png')
        if os.path.exists(path) and os.path.getsize(path) > 1000: continue
        sc.frame_set(f)
        if before: before(f)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)


def encode(frames_dir, audio, out, fps=30, start=0):
    cmd = ['ffmpeg', '-v', 'error', '-y', '-framerate', str(fps), '-start_number', str(start), '-i', os.path.join(frames_dir, 'f%04d.png')]
    if audio: cmd += ['-i', audio, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest']
    cmd += ['-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    subprocess.run(cmd, check=True)
