"""Replay independent media acceptance before freezing a transfer receipt."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PACK=Path(__file__).resolve().parents[1]


def load_local(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    if spec is None or spec.loader is None:
        raise ValueError("expected trusted companion checkout")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def command(root,*args):
    proc=subprocess.run([sys.executable,*map(str,args)],cwd=root,capture_output=True,text=True)
    if proc.returncode not in (0,1):
        raise RuntimeError(proc.stderr or f"unexpected exit {proc.returncode}")
    return proc.returncode


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(cadence,onset,latin,cjk):
    cadence=Path(cadence).resolve();onset=Path(onset).resolve()
    font=load_local(cadence/"subtitle_font_replay.py","native_font_replay")
    sys.path.insert(0,str(onset))
    try:
        wave_fixture=load_local(onset/"test_wave_cue_receipt.py","native_wave_fixture")
    finally:
        sys.path.pop(0)
    rows=[]
    with tempfile.TemporaryDirectory(prefix="media-receipt-") as td:
        root=Path(td)
        (root/"caption.ass").write_text(font.ASS,encoding="utf-8")
        good,good_log=font.render("ffmpeg",root,"with-cjk",[latin,cjk])
        bad,bad_log=font.render("ffmpeg",root,"without-cjk",[latin])
        if good==bad or good_log["unresolved_glyph_lines"]!=0 or bad_log["unresolved_glyph_lines"]<1:
            raise RuntimeError("font fixture did not separate outcomes")
        audio=root/"reference.wav";copied=root/"copied.wav"
        wave_fixture.fixture(audio)
        subprocess.run(["ffmpeg","-v","error","-i",str(audio),"-c","copy",str(copied)],check=True)
        cue=load_local(onset/"wave_cue_receipt.py","native_cue_receipt")
        audio_observation=cue.compare(audio,copied)
        if not audio_observation["same_pcm"] or audio_observation["same_cues"]:
            raise RuntimeError("native copy did not reproduce independent cue loss")
        approved=root/"approved";approved.mkdir()
        for path,data in [("caption.ass",(root/"caption.ass").read_bytes()),("frame.rgb",good),("audio.wav",audio.read_bytes())]:
            (approved/path).write_bytes(data)
        frozen=root/"approved.json"
        if command(PACK,"-m","packreceipt","scan",approved,"--out",frozen)!=0:raise RuntimeError("scan failed")
        pin=digest(frozen)
        for name,frame,wav,want in [
            ("exact",good,audio,(0,0,0,0)),("missing_font",bad,audio,(1,0,0,1)),
            ("missing_cues",good,copied,(0,1,0,1)),("both",bad,copied,(1,1,0,1))]:
            stage=root/(name+"-stage");stage.mkdir()
            (stage/"caption.ass").write_bytes((approved/"caption.ass").read_bytes())
            (stage/"frame.rgb").write_bytes(frame)
            shutil.copyfile(wav,stage/"audio.wav")
            sample_diff=sum(good[i:i+3]!=frame[i:i+3] for i in range(0,len(good),3))
            frame_exit=int(sample_diff!=0)
            cue_exit=command(onset,"wave_cue_receipt.py",approved/"audio.wav",stage/"audio.wav")
            local_receipt=root/(name+"-sender.json")
            if command(PACK,"-m","packreceipt","scan",stage,"--out",local_receipt)!=0:raise RuntimeError("scan failed")
            receiver=root/(name+"-received");shutil.copytree(stage,receiver)
            same_transfer=command(PACK,"-m","packreceipt","verify",local_receipt,receiver,
                                  "--html",root/(name+"-self.html"))
            approved_transfer=command(PACK,"-m","packreceipt","verify",frozen,receiver,
                                      "--require-manifest-sha256",pin,"--html",root/(name+"-approved.html"))
            actual=(frame_exit,cue_exit,same_transfer,approved_transfer)
            if actual!=want:raise RuntimeError(f"{name}: expected {want}, received {actual}")
            rows.append({"case":name,"different_frame_pixels":sample_diff,"frame_exit":frame_exit,
                         "cue_exit":cue_exit,"receipt_of_own_stage_exit":same_transfer,
                         "approved_bytes_exit":approved_transfer})
    return {"scope":"synthetic_media_handoff","ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],
            "same_pcm_after_copy":audio_observation["same_pcm"],"missing_cue_ids":audio_observation["missing_ids"],
            "missing_font_unresolved_glyph_lines":bad_log["unresolved_glyph_lines"],"cases":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cadence-dir",type=Path,required=True);p.add_argument("--onset-dir",type=Path,required=True)
    p.add_argument("--latin",type=Path,required=True);p.add_argument("--cjk",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(replay(a.cadence_dir,a.onset_dir,a.latin,a.cjk),indent=2))


if __name__=="__main__":
    main()
