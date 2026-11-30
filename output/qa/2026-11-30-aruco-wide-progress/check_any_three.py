from pathlib import Path
import sys,json,itertools,copy
import cv2,numpy as np
import tempfile
root=Path(__file__).resolve().parents[3];bundle=root/'research/2026-11-24-aruco-localisation/demo';work=Path(sys.argv[1]) if len(sys.argv)>1 else Path(tempfile.mkdtemp(prefix='aruco-synthetic-'))
work.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(bundle));import aruco_demo as d
base={'table_width_mm':1000,'table_depth_mm':470,'reference_centres_mm':{'0':[0,0],'1':[1000,0],'2':[1000,470],'3':[0,470]},'target_id':4,'allow_three_references':True,'reference_marker_size_mm':60,'reference_layout_mode':'l_shape','use_id3_reference':True}
H=np.float64([[1.16,.12,140],[-.08,-1.1,720],[0,0,1]])
P=cv2.getPerspectiveTransform(np.float32([[0,0],[1000,0],[1000,470],[0,470]]),np.float32([[130,730],[1330,680],[1280,110],[190,130]]))
def corners(x,y,side,transform):
    half=side/2
    points=np.float32([[-half,half],[half,half],[half,-half],[-half,-half]])+[x,y]
    return cv2.perspectiveTransform(points.astype(np.float32)[None],transform)[0]
def markers(target=(500,200),missing=None,transform=H):
    items=[(i,corners(*base['reference_centres_mm'][str(i)],60,transform)) for i in range(4) if i!=missing]
    if missing!=4:items.append((4,corners(*target,40,transform)))
    return items
# A fourth visible reference must not turn a rejected strict calibration into an accepted pose.
for missing_id in (None, 3):
    smaller_print = [(i, corners(*xy, 25, H)) for i, xy in enumerate(base['reference_centres_mm'].values()) if i != missing_id]
    smaller_print.append((4, corners(500, 200, 40, H)))
    rejected = d.locate(smaller_print, {**base, 'three_reference_method':'projective'})
    assert rejected.get('geometry_error_code') == 'REFERENCE_CALIBRATION_MISMATCH' and rejected['pose'] is None
    assert d.locate(smaller_print, {**base, 'three_reference_method':'affine_approx'})['coordinate_quality'] == 'approximate'
cases=[]
for method in ['affine_approx','projective']:
    cfg={**base,'three_reference_method':method};d.validate_layout(cfg)
    for missing in [None,0,1,2,3]:
        for pos in [(300,130),(500,200),(700,310)]:
            r=d.locate(markers(pos,missing,H if method=='affine_approx' else P),cfg)
            assert r['status']=='TRACKING',(method,missing,r)
            expected=[i for i in range(4) if i!=missing]
            assert r['reference_ids_used']==expected,r
            assert np.linalg.norm(np.array(r['pose'][:2])-pos)<.005,(method,missing,r)
            if missing==0:assert r['pose'][0]>250 # origin did not move to another tag
            if method=='affine_approx':assert r['coordinate_quality']=='approximate'
            cases.append({'method':method,'missing':missing,'target':pos,'used':expected})
    for pair in itertools.combinations(range(4),2):
        items=[(i,c) for i,c in markers() if i in pair or i==4]
        r=d.locate(items,cfg);assert r['status']=='WAITING_REFERENCES' and r['pose'] is None,r
    r=d.locate(markers(missing=4),cfg);assert r['status']=='TARGET_LOST' and r['pose'] is None
    for duplicate in range(5):
        items=markers();items.append((duplicate,dict(items)[duplicate]))
        assert d.locate(items,cfg)['status']=='DUPLICATE_ID'
    # Invisible anchors have no output table coordinate; visible ID3 is an actual calibrated anchor.
    items=markers(missing=0);r=d.locate(items,cfg);positions=d.marker_positions(items,r,cfg)
    assert positions[0]['table_mm'] is None and positions[3]['table_mm']==[0,470]
legacy={**base,'use_id3_reference':False,'three_reference_method':'affine_approx'}
assert d.locate(markers(missing=0),legacy)['status']=='WAITING_REFERENCES'
r=d.locate(markers(),legacy);assert r['reference_ids_used']==[0,1,2]
assert d.marker_positions(markers(),r,legacy)[3]['table_mm'] is None
# Synthetic rendered images for the browser, clearly labelled.
dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
detector=cv2.aruco.ArucoDetector(dictionary)
rendered=[]
for missing in [None,0,1,2,3]:
    image=np.full((850,1480),255,np.uint8)
    for i,c in markers(missing=missing,transform=P):
        tile=cv2.aruco.generateImageMarker(dictionary,i,180)
        warp=cv2.getPerspectiveTransform(np.float32([[0,0],[179,0],[179,179],[0,179]]),c)
        image=np.minimum(image,cv2.warpPerspective(tile,warp,(1480,850),flags=cv2.INTER_NEAREST,borderValue=255))
    image=cv2.cvtColor(image,cv2.COLOR_GRAY2BGR)
    cv2.putText(image,'SYNTHETIC TEST - '+('ALL REFERENCES' if missing is None else f'MISSING ID {missing}'),(160,45),cv2.FONT_HERSHEY_SIMPLEX,.8,(30,70,180),2)
    name=f'missing_{missing if missing is not None else "none"}.png';cv2.imwrite(str(work/name),image)
    found=d.detect(image,detector)
    for method in ['affine_approx','projective']:
        cfg={**base,'three_reference_method':method};r=d.locate(found,cfg);assert r['status']=='TRACKING',(missing,method,r)
    rendered.append(name)
report={'synthetic_only':True,'exact_geometry_cases':len(cases),'strict_and_approximate_each_missing_0_1_2_3':True,'origin_fixed_when_id0_hidden':True,'two_references_and_target_lost_clear_pose':True,'duplicate_each_reference_and_target_rejected':True,'legacy_id3_ignored_until_enabled':True,'browser_fixtures':rendered,'not_a_physical_accuracy_test':True}
(work/'verification.json').write_text(json.dumps(report,indent=2));(work/'layout.json').write_text(json.dumps({**base,'three_reference_method':'affine_approx'},indent=2))
print(json.dumps(report))
