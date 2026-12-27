"""NumPy inference from the original trained 1D-CNN tensors.
Architecture: same-padded convolution, ReLU, max pooling, global mean/max, dense, softmax.
Synthetic-only research, not medically validated.
"""
import numpy as np
from pathlib import Path
def load():
    with np.load(Path(__file__).with_name('model_numpy.npz'),allow_pickle=False) as f:
        return {k:f[k] for k in f.files}
def conv(x,w,b):
    pad=w.shape[-1]//2
    y=np.lib.stride_tricks.sliding_window_view(np.pad(x,((0,0),(0,0),(pad,pad))),w.shape[-1],axis=2)
    return np.maximum(np.einsum('bclk,ock->bol',y,w,optimize=True)+b[None,:,None],0)
def scores(x,m):
    x=np.asarray(x,dtype=np.float32)
    x=conv(x,m['w0'],m['b0'])
    x=x.reshape(x.shape[0],x.shape[1],-1,2).max(axis=3)
    x=conv(x,m['w1'],m['b1'])
    x=conv(x,m['w2'],m['b2'])
    x=np.concatenate([x.mean(axis=2),x.max(axis=2)],axis=1)
    a=x@m['w3'].T+m['b3']
    e=np.exp(a-a.max(axis=1,keepdims=True));return e/e.sum(axis=1,keepdims=True)
