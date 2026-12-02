<?php
/**
 * Add the stationery used in the Group 2 classroom exercise.
 * Run with wp eval-file inside the dedicated local test shop.
 */
if (!defined('WP_CLI') || !WP_CLI || !defined('DB_NAME') || DB_NAME !== 'fyp_basket' ||
    !function_exists('FYP\\ReviewedCheckout\\sandbox_ready') ||
    !\FYP\ReviewedCheckout\sandbox_ready()) {
    throw new RuntimeException('An enrolled FYP classroom WooCommerce sandbox is required.');
}

$items = [
    ['FYP-CLASS-A5-DOT', 'A5 点阵笔记本 / A5 dotted notebook', '24.00', 'A5 · 点阵 · 80 页'],
    ['FYP-CLASS-A5-RULED', 'A5 横线笔记本 / A5 ruled notebook', '28.00', 'A5 · 横线 · 96 页'],
    ['FYP-CLASS-A6-POCKET', 'A6 口袋笔记本 / A6 pocket notebook', '22.00', 'A6 · 空白 · 64 页'],
];
foreach ($items as [$sku, $name, $price, $description]) {
    $id = wc_get_product_id_by_sku($sku);
    if ($id) {
        $product = wc_get_product($id);
        if (!$product || $product->get_meta('_fyp_classroom_catalogue') !== 'stationery-v1') {
            WP_CLI::error('The requested SKU already belongs to another product.');
        }
        WP_CLI::log('Already enrolled: ' . $sku);
        continue;
    }
    $product = new WC_Product_Simple();
    $product->set_name($name);
    $product->set_sku($sku);
    $product->set_status('publish');
    $product->set_catalog_visibility('visible');
    $product->set_short_description($description);
    $product->set_regular_price($price);
    $product->set_virtual(false);
    $product->set_manage_stock(true);
    $product->set_stock_quantity(200);
    $product->set_backorders('no');
    $product->add_meta_data('_fyp_classroom_catalogue', 'stationery-v1', true);
    $product->save();
    WP_CLI::log('Enrolled: ' . $sku);
}
