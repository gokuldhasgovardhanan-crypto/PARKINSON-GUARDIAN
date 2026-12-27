"""Synthetic signal generator: no patient data and no clinical labels."""
import numpy as np
CLASSES=['routine_motion','oscillatory_pattern','low_motion','impact_pattern']
RATE=50
N=128
def simulate(label, seed, subject=0):
    rng=np.random.default_rng(seed); p=np.random.default_rng(100000+subject)
    t=np.arange(N)/RATE; phase=rng.uniform(0,2*np.pi)
    x=rng.normal(0,.025,(N,6));x[:,2]+=1+p.normal(0,.02)
    gain=p.uniform(.75,1.25)
    if label=='routine_motion':
        f=rng.uniform(.85,2.3)
        x[:,0]+=.30*gain*np.sin(2*np.pi*f*t+phase)
        x[:,1]+=.18*np.sin(2*np.pi*f*t+phase/2); x[:,2]+=.12*np.cos(2*np.pi*f*t)
        x[:,3]+=.8*np.sin(2*np.pi*f*t+phase)
    elif label=='oscillatory_pattern':
        f=rng.uniform(3.5,6.8)
        x[:,0]+=.22*gain*np.sin(2*np.pi*f*t+phase); x[:,3]+=.65*np.cos(2*np.pi*f*t+phase)
    elif label=='low_motion':
        x[:,0]+=.008*np.sin(t); x[:,3]*=.15
    elif label=='impact_pattern':
        j=rng.integers(25,100); pulse=np.exp(-((np.arange(N)-j)/2.8)**2)
        x[:,2]+=rng.uniform(1.8,3.0)*pulse; x[:,1]+=.8*pulse; x[j:,3]+=.32
    else:raise ValueError('unsupported synthetic scenario')
    return x.astype(np.float32)
