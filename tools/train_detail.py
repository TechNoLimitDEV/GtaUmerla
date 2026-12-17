"""Train on procedurally generated blurred and noisy edges. Requires scikit-learn."""
import json
import numpy as np
import cv2
from sklearn.neural_network import MLPRegressor

rng=np.random.default_rng(42)
samples=[]
for i in range(150):
    y=rng.integers(35,220,(16,16),dtype=np.uint8)
    y=cv2.resize(y,(192,192),interpolation=cv2.INTER_CUBIC)
    for _ in range(60):
        a,b=rng.integers(0,192,(2,2))
        cv2.line(y,a,b,int(rng.integers(20,235)),int(rng.integers(1,7)),cv2.LINE_AA)
    noisy=cv2.GaussianBlur(y,(5,5),rng.uniform(.48,.95))
    noisy=np.clip(noisy+rng.normal(0,rng.uniform(1,11),y.shape),0,255).astype(np.uint8)
    blur=cv2.GaussianBlur(noisy,(3,3),0)
    d=cv2.addWeighted(noisy,1,blur,-1,128)
    edge=cv2.blur(cv2.absdiff(noisy,blur),(5,5))
    low=cv2.blur(d,(3,3)).astype(float)-128
    rows=np.column_stack([d.ravel().astype(float)-128,edge.ravel(),low.ravel(),(y.astype(float)-noisy).ravel()])
    samples.append(rows[::19])
data=np.vstack(samples)
net=MLPRegressor(hidden_layer_sizes=(20,12),activation='relu',random_state=7,batch_size=512,max_iter=70,learning_rate_init=.004)
net.fit(data[:250000,:3]/16,data[:250000,3]/16)
x=data[250000:]
pred=16*net.predict(x[:,:3]/16)
print('RMSE before/after',np.std(x[:,3]),np.std(x[:,3]-pred))
with open('detail_weights.json','w') as f:
    json.dump([[w.round(7).tolist(),b.round(7).tolist()] for w,b in zip(net.coefs_,net.intercepts_)],f)
