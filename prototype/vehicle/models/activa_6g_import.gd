@tool
extends EditorScenePostImport
## Share byte-identical atlas textures built by Godot's glTF importer.


func _post_import(scene: Node) -> Object:
	var materials := {}
	var atlas := {}
	for instance: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		for index in range(instance.mesh.get_surface_count()):
			var material := instance.mesh.surface_get_material(index) as BaseMaterial3D
			if material == null or materials.has(material):
				continue
			materials[material] = true
			for property: Dictionary in material.get_property_list():
				var slot := StringName(property.name)
				if not String(slot).ends_with("_texture"):
					continue
				var value: Variant = material.get(slot)
				if not value is PortableCompressedTexture2D:
					continue
				var texture := value as PortableCompressedTexture2D
				if texture._data.is_empty():
					continue
				var hash := HashingContext.new()
				hash.start(HashingContext.HASH_SHA256)
				hash.update(texture._data)
				var key := "%s:%s" % [hash.finish().hex_encode(), texture.size_override]
				var shared: PortableCompressedTexture2D = atlas.get(key)
				if shared == null:
					atlas[key] = texture
				elif shared.size_override == texture.size_override and shared._data == texture._data:
					material.set(slot, shared)
	return scene
