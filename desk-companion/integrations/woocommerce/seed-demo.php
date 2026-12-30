<?php
/** Optional virtual inventory for the isolated WooCommerce checkout. */
if (!defined('WP_CLI') || !WP_CLI || !function_exists('Alice\WooDemo\ready') || !\Alice\WooDemo\ready()) {
    throw new RuntimeException('A registered, development-only Dummy Payments shop is required.');
}
$rows = [
    ['TEE-COTTON-W-XL', '纯白 T恤 · Cotton crew T-shirt · White XL', 79],
    ['TEE-LINEN-W-XL', '纯白 T恤 · Linen T-shirt · White XL', 112],
    ['TEE-COTTON-W-L', '纯白 T恤 · Cotton crew T-shirt · White L', 68],
    ['TEE-COTTON-B-XL', '黑色 T恤 · Cotton crew T-shirt · Black XL', 73],
    ['NOTE-A5', 'A5 点阵笔记本 · Dotted notebook', 26],
    ['USB-C-128', '双接口 U盘 · Dual USB flash drive · 128GB', 65],
    ['USB-A-64', '经典 U盘 · USB flash drive · 64GB', 37],
    ['WATER-BOTTLE', '保温杯 · Water bottle · 500ml', 99],
];
foreach ($rows as [$key, $name, $price]) {
    if (wc_get_product_id_by_sku('DEMO-'.$key)) {
        continue;
    }
    $item = new WC_Product_Simple();
    $item->set_status('publish');
    $item->set_virtual(true);
    $item->set_sku('DEMO-'.$key);
    $item->set_name($name);
    $item->set_regular_price((string)$price);
    $item->set_tax_status('none');
    $item->save();
}
