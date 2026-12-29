import hid
for d in hid.enumerate(0x320F, 0):
    print(f"pid={d['product_id']:04x} if={d['interface_number']} usage_page={d['usage_page']:04x} usage={d['usage']:04x} rel={d['release_number']:04x} {d['manufacturer_string']!r} {d['product_string']!r}")
