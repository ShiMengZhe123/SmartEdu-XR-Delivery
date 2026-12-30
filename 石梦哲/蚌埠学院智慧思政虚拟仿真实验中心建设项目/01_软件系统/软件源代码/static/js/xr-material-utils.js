export function createMaterialTinter(THREE) {
  const importedMaterialColors = new WeakMap();

  return function setMaterialColor(object, color) {
    const tint = new THREE.Color(color || "#ffffff");
    object.traverse((child) => {
      if (!child.isMesh || !child.material) return;
      let entry = importedMaterialColors.get(child);
      if (!entry) {
        const isArray = Array.isArray(child.material);
        const original = isArray ? child.material : [child.material];
        const owned = original.map((material) => material.clone());
        entry = {
          owned,
          base: original.map((material) => material.color?.clone() || null),
        };
        importedMaterialColors.set(child, entry);
        child.material = isArray ? owned : owned[0];
      }
      entry.owned.forEach((material, index) => {
        if (material.color && entry.base[index]) {
          material.color.copy(entry.base[index]).multiply(tint);
        }
      });
    });
  };
}
