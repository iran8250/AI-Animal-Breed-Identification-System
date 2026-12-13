"""EfficientNet-B0 training. Folders: dataset/train/Cattle__Gir/*.jpg and dataset/val/Cattle__Gir/*.jpg"""
import argparse,json
from pathlib import Path
import torch
from torch import nn
from torch.utils.data import DataLoader
from torchvision import datasets,models,transforms
from sklearn.metrics import classification_report,confusion_matrix
p=argparse.ArgumentParser();p.add_argument('--data',default='dataset');p.add_argument('--epochs',type=int,default=12);p.add_argument('--batch-size',type=int,default=16);a=p.parse_args()
dev='cuda' if torch.cuda.is_available() else 'cpu';norm=transforms.Normalize([.485,.456,.406],[.229,.224,.225])
tr=transforms.Compose([transforms.Resize((224,224)),transforms.RandomHorizontalFlip(),transforms.RandomRotation(10),transforms.ToTensor(),norm]);va=transforms.Compose([transforms.Resize((224,224)),transforms.ToTensor(),norm])
train=datasets.ImageFolder(Path(a.data)/'train',transform=tr);valid=datasets.ImageFolder(Path(a.data)/'val',transform=va)
if train.classes!=valid.classes or len(train.classes)<2: raise ValueError('Train/val class folders must match and contain at least two classes')
dl=DataLoader(train,batch_size=a.batch_size,shuffle=True);vl=DataLoader(valid,batch_size=a.batch_size)
m=models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT);m.classifier[1]=nn.Linear(m.classifier[1].in_features,len(train.classes));m.to(dev);opt=torch.optim.AdamW(m.parameters(),lr=1e-4);lossfn=nn.CrossEntropyLoss()
for ep in range(a.epochs):
 m.train();total=0
 for x,y in dl: x,y=x.to(dev),y.to(dev);opt.zero_grad();loss=lossfn(m(x),y);loss.backward();opt.step();total+=loss.item()
 m.eval();ys=[];ps=[]
 with torch.no_grad():
  for x,y in vl: ps.extend(m(x.to(dev)).argmax(1).cpu().tolist());ys.extend(y.tolist())
 acc=sum(i==j for i,j in zip(ys,ps))/max(1,len(ys));print(f'Epoch {ep+1}/{a.epochs}: loss={total/max(1,len(dl)):.4f}, validation_accuracy={acc:.4f}')
print(classification_report(ys,ps,target_names=train.classes,zero_division=0));print(confusion_matrix(ys,ps))
Path('models').mkdir(exist_ok=True);torch.save(m.cpu().state_dict(),'models/breed_efficientnet.pth');Path('models/class_names.json').write_text(json.dumps([x.replace('__','/',1) for x in train.classes],indent=2));print('Saved classifier and class names in models/')
