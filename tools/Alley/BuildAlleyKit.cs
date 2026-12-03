using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

public static class BuildAlleyKit
{
    const string MeshDir = "Assets/Art/Meshes/Alley/";
    const string MatDir = "Assets/Art/Materials/Alley/";
    const string PrefDir = "Assets/Prefabs/Roads/Alley/";
    static readonly List<string> files = new List<string>();

    static Mesh Strip(string name, float width, float length, int spans, float gap)
    {
        var vertices = new List<Vector3>();
        var triangles = new List<int>();
        var uv = new List<Vector2>();
        for (int i = 0; i < spans; ++i)
        {
            float low = -length / 2 + i * length / spans + (i == 0 ? 0 : gap / 2);
            float high = -length / 2 + (i + 1) * length / spans - (i == spans - 1 ? 0 : gap / 2);
            int start = vertices.Count;
            foreach (var p in new[] {new Vector3(-width/2,0,low), new Vector3(-width/2,0,high),
                                      new Vector3(width/2,0,high), new Vector3(width/2,0,low)})
            {
                vertices.Add(p);
                uv.Add(new Vector2(p.x / width + .5f, p.z / length + .5f));
            }
            foreach (int index in new[]{0,1,2,0,2,3}) triangles.Add(start + index);
        }
        var mesh = new Mesh {name = name};
        mesh.SetVertices(vertices); mesh.SetTriangles(triangles, 0); mesh.SetUVs(0, uv);
        mesh.RecalculateNormals(); mesh.RecalculateBounds();
        return mesh;
    }

    static Mesh Cover()
    {
        const int sides = 32;
        var vertices = new List<Vector3>();
        var triangles = new List<int>();
        // Raised rim, recessed groove, and broad cast-iron face share one material.
        var rings = new[]{new Vector2(.60f,0f),new Vector2(.60f,.015f),
            new Vector2(.585f,.020f),new Vector2(.553f,.020f),new Vector2(.547f,.012f),
            new Vector2(.538f,.012f),new Vector2(.532f,.018f)};
        foreach (var ring in rings)
            for (int j=0;j<sides;j++) {
                float a = j * 2f * Mathf.PI / sides;
                vertices.Add(new Vector3(ring.x*Mathf.Cos(a),ring.y,ring.x*Mathf.Sin(a)));
            }
        for (int r=0;r<rings.Length-1;r++)
            for (int j=0;j<sides;j++) {
                int a=r*sides+j, b=r*sides+(j+1)%sides;
                triangles.AddRange(new[]{a,a+sides,b,b,a+sides,b+sides});
            }
        int top=(rings.Length-1)*sides;
        for (int j=1;j<sides-1;j++)
            triangles.AddRange(new[]{0,j,j+1,top,top+j+1,top+j});
        var mesh = new Mesh {name="ManholeCover_120cm"};
        mesh.SetVertices(vertices);mesh.SetTriangles(triangles,0);
        mesh.RecalculateNormals();mesh.RecalculateBounds();return mesh;
    }

    static GameObject Save(Mesh mesh, Material reference, string matName, Color color, float metal)
    {
        var mat=new Material(reference){name=matName};
        mat.SetColor("_BaseColor",color); mat.SetColor("_Color",color);
        mat.SetFloat("_Metallic",metal);mat.SetFloat("_Smoothness",metal>0?.3f:.1f);
        string meshPath=MeshDir+mesh.name+".asset", matPath=MatDir+matName+".mat", prefabPath=PrefDir+mesh.name+".prefab";
        AssetDatabase.CreateAsset(mesh,meshPath);AssetDatabase.CreateAsset(mat,matPath);
        var root=new GameObject(mesh.name,typeof(MeshFilter),typeof(MeshRenderer));
        root.layer=0;root.GetComponent<MeshFilter>().sharedMesh=mesh;
        var renderer=root.GetComponent<MeshRenderer>();
        renderer.sharedMaterial=mat;renderer.shadowCastingMode=ShadowCastingMode.Off;renderer.receiveShadows=true;
        var prefab=PrefabUtility.SaveAsPrefabAsset(root,prefabPath);
        UnityEngine.Object.DestroyImmediate(root);
        files.AddRange(new[]{meshPath,matPath,prefabPath});
        return prefab;
    }

    static GameObject Place(GameObject prefab,Vector3 p,float yaw=0)
    {
        var panel=(GameObject)PrefabUtility.InstantiatePrefab(prefab);
        panel.transform.SetPositionAndRotation(p,Quaternion.Euler(0,yaw,0));return panel;
    }

    public static void Build()
    {
        string output=Environment.GetEnvironmentVariable("ALLEY_OUTPUT");
        foreach (var dir in new[]{MeshDir,MatDir,PrefDir}) Directory.CreateDirectory(dir);
        AssetDatabase.Refresh();
        var reference=AssetDatabase.LoadAssetAtPath<Material>("Assets/Reference/Road_Asphalt.mat");
        if (reference.shader.name!="Universal Render Pipeline/Lit")
            throw new Exception("URP Lit reference unavailable.");
        var alley=Save(Strip("AlleyStrip_04x64",4,64,2,0),reference,"Mat_Alley_Concrete",new Color(.574f,.565f,.545f,1),0);
        var path=Save(Strip("PathStrip_02x32",2,32,8,.04f),reference,"Mat_Path_Brick",new Color(.64f,.464f,.366f,1),0);
        var cover=Save(Cover(),reference,"Mat_Manhole_Iron",new Color(.28f,.296f,.30f,1),.55f);
        AssetDatabase.SaveAssets();
        AssetDatabase.ExportPackage(files.ToArray(),Path.Combine(output,"Alley_Kit.unitypackage"),ExportPackageOptions.Default);
        Preview(output, reference, alley, path, cover);
    }

    static void Preview(string output, Material reference, GameObject alley, GameObject path, GameObject cover)
    {
        ShaderUtil.allowAsyncCompilation = false;
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var along=Place(alley,new Vector3(0,.020f,0));
        var across=Place(alley,new Vector3(0,.021f,0),90);
        var walk=Place(path,new Vector3(12,.020f,18));
        Place(cover,new Vector3(0,.0215f,0));
        foreach(var panel in new[]{along,across,walk}) {
            var mesh=panel.GetComponent<MeshFilter>().sharedMesh;
            var b=panel.GetComponent<Renderer>().bounds;
            Debug.LogFormat("ALLEY_INSPECT {0} center {1:F4} size {2:F4} triangles {3} submeshes {4} layer {5}", panel.name,b.center,b.size,mesh.triangles.Length/3,mesh.subMeshCount,panel.layer);
        }
        var pipeline=UniversalRenderPipelineAsset.Create();
        GraphicsSettings.defaultRenderPipeline=pipeline; QualitySettings.renderPipeline=pipeline;
        var floor=GameObject.CreatePrimitive(PrimitiveType.Plane);floor.transform.localScale=Vector3.one*8;
        var turf=new Material(reference); turf.SetColor("_BaseColor",new Color(.34f,.39f,.32f,1));
        floor.GetComponent<Renderer>().sharedMaterial=turf;
        RenderSettings.ambientMode=AmbientMode.Flat;RenderSettings.ambientLight=Color.gray;
        var sun=new GameObject("Sun").AddComponent<Light>();sun.type=LightType.Directional;sun.intensity=1.15f;
        sun.transform.rotation=Quaternion.Euler(48,-35,0);
        var cam=new GameObject("Overview").AddComponent<Camera>();cam.orthographic=true;cam.orthographicSize=39;
        cam.transform.position=new Vector3(0,65,-24);cam.transform.LookAt(Vector3.zero);
        var target=new RenderTexture(1000,900,24);cam.nearClipPlane=40;cam.farClipPlane=100;cam.targetTexture=target;cam.Render();cam.Render();
        RenderTexture.active=target;var img=new Texture2D(1000,900,TextureFormat.RGB24,false);
        img.ReadPixels(new Rect(0,0,1000,900),0,0);img.Apply();
        File.WriteAllBytes(Path.Combine(output,"Placement.png"),img.EncodeToPNG());
        RenderTexture.active = null;
        cam.targetTexture = null;
        target.Release();
    }
}
