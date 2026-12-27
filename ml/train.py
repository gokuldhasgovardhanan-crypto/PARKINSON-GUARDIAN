"""Train 1D-CNN on synthetic generator groups; held-out synthetic groups only."""
import json, pathlib, random, numpy as np
import torch
from torch import nn
from ml.patterns import simulate,CLASSES,N,RATE
ROOT=pathlib.Path(__file__).resolve().parent
class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv=nn.Sequential(nn.Conv1d(6,24,7,padding=3),nn.ReLU(),nn.MaxPool1d(2),nn.Conv1d(24,32,5,padding=2),nn.ReLU(),nn.Conv1d(32,32,3,padding=1),nn.ReLU())
        self.head=nn.Linear(64,4)
    def forward(self,x):
        y=self.conv(x);return self.head(torch.cat([y.mean(2),y.amax(2)],dim=1))
def groups(ids,n=20):
    X=[];Y=[];G=[]
    for g in ids:
        for k,c in enumerate(CLASSES):
            for i in range(n):
                X.append(simulate(c,g*10000+k*100+i,g).T);Y.append(k);G.append(g)
    return torch.tensor(np.stack(X)),torch.tensor(Y),G
if __name__=='__main__':
    torch.manual_seed(42);torch.set_num_threads(2);np.random.seed(42);random.seed(42)
    X,y,_=groups(range(36)); v,vy,_=groups(range(36,44),16); t,ty,_=groups(range(44,54),16)
    net=Net();opt=torch.optim.Adam(net.parameters(),lr=.002);lossfn=nn.CrossEntropyLoss();history=[]
    loader=torch.utils.data.DataLoader(torch.utils.data.TensorDataset(X,y),batch_size=64,shuffle=True)
    for e in range(12):
        net.train();losses=[]
        for a,b in loader:
            opt.zero_grad();loss=lossfn(net(a),b);loss.backward();opt.step();losses.append(float(loss.detach()))
        net.eval()
        with torch.no_grad():acc=float((net(v).argmax(1)==vy).float().mean())
        history.append({'epoch':e+1,'loss':round(sum(losses)/len(losses),5),'validation_accuracy':round(acc,5)})
    with torch.no_grad(): pred=net(t).argmax(1)
    cm=[[int(((ty==i)&(pred==j)).sum()) for j in range(4)] for i in range(4)]
    report={'name':'PG synthetic IMU CNN','version':'synthetic-cnn-1.0','data':'Synthetic generator groups only; no clinical validity','train_windows':len(y),'validation_windows':len(vy),'test_windows':len(ty),'group_split':{'train':36,'validation':8,'test':10},'classes':CLASSES,'test_accuracy':float((pred==ty).float().mean()),'confusion_matrix':cm,'hist':history,'sample_rate_hz':RATE,'window_samples':N}
    torch.save(net.state_dict(),ROOT/'model.pt');(ROOT/'metrics.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
