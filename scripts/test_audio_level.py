import argparse,time,numpy as np,sounddevice as sd
p=argparse.ArgumentParser(); p.add_argument("--device",type=int,required=True); p.add_argument("--seconds",type=float,default=10); a=p.parse_args()
info=sd.query_devices(a.device); print(f"Listening to {info['name']} | inputs={info['max_input_channels']} | rate={info['default_samplerate']}")
def cb(indata,frames,time_info,status):
    x=np.asarray(indata,dtype=np.float32); x=x.mean(axis=1) if x.ndim==2 else x
    print(f"\rRMS={np.sqrt(np.mean(x*x)):.6f}",end="",flush=True)
with sd.InputStream(device=a.device,channels=1,samplerate=int(info['default_samplerate']),blocksize=2048,dtype="float32",callback=cb): time.sleep(a.seconds)
print()
