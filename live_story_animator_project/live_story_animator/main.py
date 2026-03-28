from __future__ import annotations
import argparse
import json
import os
import shlex
import subprocess
from pathlib import Path


def run(cmd: str, cwd: str | None = None):
    print(f"\n$ {cmd}")
    result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout.rstrip())
    if result.stderr:
        print(result.stderr.rstrip())
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    return result


def make_story(prompt: str, image_path: str, duration: int):
    return {
        "title": "Martial Arts Training — 20s Character Animatic",
        "prompt": prompt,
        "reference_image": image_path,
        "duration_sec": duration,
        "style": "stylized motion animatic from concept art reference",
        "character": {
            "summary": "Athletic woman with dark tied-back hair, grey sleeveless training top, dark pants, calm focused expression, strong shoulders and arms.",
            "source": image_path,
        },
        "scenes": [
            {
                "id": "s01",
                "start": 0,
                "end": 5,
                "label": "Centering stance",
                "action": "The fighter stands in profile, breathes in, settles weight, and prepares for training.",
                "overlay": "Centering stance"
            },
            {
                "id": "s02",
                "start": 5,
                "end": 10,
                "label": "Guard up",
                "action": "She raises her mental guard, shoulders engage, and focus sharpens before the drill begins.",
                "overlay": "Guard up"
            },
            {
                "id": "s03",
                "start": 10,
                "end": 15,
                "label": "Strike drill",
                "action": "The sequence implies fast martial arts repetitions: jab, elbow, knee, and reset rhythm.",
                "overlay": "Strike drill"
            },
            {
                "id": "s04",
                "start": 15,
                "end": 20,
                "label": "Controlled finish",
                "action": "Training ends with a disciplined exhale and composed ready posture.",
                "overlay": "Controlled finish"
            }
        ]
    }


def ffmpeg_clip(image: Path, text: str, duration: int, out_path: Path, zoom_expr: str, x_expr: str, y_expr: str):
    safe_text = text.replace(':', '\\:').replace("'", "\\'")
    cmd = (
        f"ffmpeg -y -loop 1 -i {shlex.quote(str(image))} "
        f"-f lavfi -i anullsrc=r=48000:cl=stereo -shortest "
        f"-filter_complex \""
        f"[0:v]scale=1280:1920,zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':"
        f"d={duration*24}:s=1280x720:fps=24,"
        f"drawbox=x=0:y=610:w=1280:h=110:color=black@0.35:t=fill,"
        f"drawtext=text='{safe_text}':fontcolor=white:fontsize=42:x=(w-text_w)/2:y=645"
        f"[v]\" "
        f"-map \"[v]\" -map 1:a -t {duration} -c:v libx264 -pix_fmt yuv420p -c:a aac {shlex.quote(str(out_path))}"
    )
    run(cmd)


def main():
    parser = argparse.ArgumentParser(description="Live Story Animator Demo")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--duration", type=int, default=20)
    args = parser.parse_args()

    root = Path(__file__).parent
    output = root / "output"
    clips = output / "clips"
    output.mkdir(exist_ok=True)
    clips.mkdir(exist_ok=True)

    story = make_story(args.prompt, args.image, args.duration)
    story_path = output / "story.json"
    storyboard_path = output / "storyboard.json"
    story_path.write_text(json.dumps(story, indent=2))
    storyboard_path.write_text(json.dumps({"shots": story["scenes"]}, indent=2))
    print(f"Wrote {story_path}")
    print(f"Wrote {storyboard_path}")

    scene_params = [
        ("Centering stance", 5, "min(zoom+0.0008,1.12)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)-140", clips / "s01.mp4"),
        ("Guard up", 5, "min(zoom+0.0012,1.18)", "iw/2-(iw/zoom/2)+60", "ih/2-(ih/zoom/2)-80", clips / "s02.mp4"),
        ("Strike drill", 5, "if(lte(on,60),1.0+on*0.0022,1.132-(on-60)*0.0012)", "iw/2-(iw/zoom/2)+110", "ih/2-(ih/zoom/2)-30", clips / "s03.mp4"),
        ("Controlled finish", 5, "max(1.0,1.16-on*0.0013)", "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)-100", clips / "s04.mp4"),
    ]

    for text, dur, z, x, y, out_path in scene_params:
        ffmpeg_clip(Path(args.image), text, dur, out_path, z, x, y)

    concat_file = output / "concat.txt"
    concat_file.write_text("".join([f"file '{(clips / f's0{i}.mp4').resolve()}'\n" for i in range(1,5)]))
    run(f"ffmpeg -y -f concat -safe 0 -i {shlex.quote(str(concat_file))} -c copy {shlex.quote(str(output / 'final_animation.mp4'))}")
    run(f"ffprobe -v error -show_entries format=duration,size -of json {shlex.quote(str(output / 'final_animation.mp4'))}")
    print("\nDone. Final video:", output / "final_animation.mp4")


if __name__ == "__main__":
    main()
