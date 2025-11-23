#!/usr/bin/env python3
"""
URDF Validation Script
Checks if the Adeept 5-DOF URDF file is properly formatted and valid.
"""

import xml.etree.ElementTree as ET
import sys
from pathlib import Path

def validate_urdf(urdf_path: str) -> bool:
    """Validate URDF file structure and content"""
    print(f"🔍 Validating URDF: {urdf_path}")
    print("=" * 60)

    # Check file exists
    if not Path(urdf_path).exists():
        print(f"❌ ERROR: File not found: {urdf_path}")
        return False
    print(f"✅ File exists")

    # Try to parse XML
    try:
        tree = ET.parse(urdf_path)
        root = tree.getroot()
        print(f"✅ XML is valid")
    except ET.ParseError as e:
        print(f"❌ XML parsing error: {e}")
        return False

    # Check root element is <robot>
    if root.tag != 'robot':
        print(f"❌ Root element must be <robot>, found: {root.tag}")
        return False
    print(f"✅ Root element is <robot>")

    # Check robot has name
    robot_name = root.get('name')
    if not robot_name:
        print(f"❌ Robot must have a name attribute")
        return False
    print(f"✅ Robot name: '{robot_name}'")

    # Count links and joints
    links = root.findall('link')
    joints = root.findall('joint')
    materials = root.findall('material')

    print(f"\n📊 URDF Structure:")
    print(f"   Materials: {len(materials)}")
    print(f"   Links: {len(links)}")
    print(f"   Joints: {len(joints)}")

    # Validate links
    print(f"\n🔗 Validating Links:")
    for i, link in enumerate(links):
        link_name = link.get('name')
        if not link_name:
            print(f"   ❌ Link {i} has no name")
            return False

        # Check for visual element
        visual = link.find('visual')
        if visual is None:
            print(f"   ⚠️  Link '{link_name}' has no visual element")
        else:
            geometry = visual.find('geometry')
            if geometry is None:
                print(f"   ❌ Link '{link_name}' visual has no geometry")
                return False

            # Check geometry type
            geom_type = None
            if geometry.find('box') is not None:
                geom_type = 'box'
            elif geometry.find('cylinder') is not None:
                geom_type = 'cylinder'
            elif geometry.find('sphere') is not None:
                geom_type = 'sphere'

            material = visual.find('material')
            mat_name = material.get('name') if material is not None else 'undefined'

            print(f"   ✅ '{link_name}' - {geom_type} - material: {mat_name}")

    # Validate joints
    print(f"\n⚙️  Validating Joints:")
    for i, joint in enumerate(joints):
        joint_name = joint.get('name')
        joint_type = joint.get('type')

        if not joint_name:
            print(f"   ❌ Joint {i} has no name")
            return False

        parent = joint.find('parent')
        child = joint.find('child')
        axis = joint.find('axis')

        if parent is None or child is None:
            print(f"   ❌ Joint '{joint_name}' missing parent or child")
            return False

        parent_link = parent.get('link')
        child_link = child.get('link')
        axis_xyz = axis.get('xyz') if axis is not None else 'none'

        print(f"   ✅ '{joint_name}' ({joint_type}): {parent_link} → {child_link} | axis: {axis_xyz}")

    # Validate materials
    print(f"\n🎨 Validating Materials:")
    for material in materials:
        mat_name = material.get('name')
        color = material.find('color')
        if color is not None:
            rgba = color.get('rgba')
            print(f"   ✅ '{mat_name}' - rgba: {rgba}")
        else:
            print(f"   ⚠️  '{mat_name}' - no color defined")

    # Final validation
    print(f"\n" + "=" * 60)
    print(f"✅ URDF validation PASSED!")
    print(f"\n📋 Summary:")
    print(f"   - {len(links)} links defined")
    print(f"   - {len(joints)} joints defined (expecting 5 for Adeept 5-DOF)")
    print(f"   - {len(materials)} materials defined")

    if len(joints) == 5:
        print(f"\n✅ Correct number of joints for 5-DOF arm!")
    else:
        print(f"\n⚠️  Warning: Expected 5 joints, found {len(joints)}")

    return True


if __name__ == "__main__":
    urdf_path = "/Users/revanshphull/spoovis/adeept_5dof.urdf"

    if len(sys.argv) > 1:
        urdf_path = sys.argv[1]

    success = validate_urdf(urdf_path)

    if success:
        print(f"\n🎯 Next step: Update Viam config to use this URDF file")
        print(f"   Config JSON: {{\"model-path\": \"{urdf_path}\"}}")

    sys.exit(0 if success else 1)
