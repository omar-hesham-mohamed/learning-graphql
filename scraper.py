import requests
import time

url = "https://mcprod.hyperone.com.eg/graphql"

query_products = """ 
query ProductsWithFacets($page: Int, $pageSize: Int, $filter: ProductAttributeFilterInput = {}, $sort: ProductAttributeSortInput = {}, $search: String) {
  connection: products(filter: $filter, currentPage: $page, pageSize: $pageSize, sort: $sort, search: $search) {
    ...pageInfo
    ...productsAggregationData
    nodes: items {
      ...productListingFields
      description { html }
      ...on ConfigurableProduct { ...configurableProductListingFields }
    }
  }
}

fragment pageInfo on Products {
  totalCount: total_count
  pageInfo: page_info {
    totalPages: total_pages
    currentPage: current_page
    pageSize: page_size
  }
}

fragment productsAggregationData on Products {
  aggregations {
    attribute: attribute_code
    label
    count
    options { label count value }
  }
}

fragment productListingFields on ProductInterface {
  id
  name
  productType: __typename
  newFrom: new_from_date
  newTo: new_to_date
  sku
  special_from_date
  special_price
  special_to_date
  stock_status
  order: featured_order
  stock: only_x_left_in_stock
  url_key
  price_range {
    maximum_price { final_price { value } regular_price { value } }
  }
  thumbnail { url label }
  categories { name url_path level excludedDistrictIds: excluded_district_ids id }
  weight_increment_step
  unit_of_measurement
  weight_base_unit
}

fragment configurableProductListingFields on ConfigurableProduct {
  configurable_options {
    label position attribute_code
    values { label store_label swatch_data { value __typename } }
  }
  variants {
    attributes { label code }
    product { ...minimalProductFields }
  }
}

fragment minimalProductFields on ProductInterface {
  id name sku stock: only_x_left_in_stock url_key
  price_range { maximum_price { final_price { value } regular_price { value } } }
  categories { name url_path id }
}
"""

headers = {"User-Agent": "Mozilla/5.0"}

# --------------------------
# Step 1: Fetch all category UIDs + names
# --------------------------
variables = {"pageSize": 1, "page": 1, "filter": {}, "sort": {}}
resp = requests.post(url, json={"query": query_products, "variables": variables}, headers=headers)
resp_json = resp.json()

category_map = {}
aggregations = resp_json['data']['connection'].get('aggregations', [])
for agg in aggregations:
    if agg.get('attribute') == 'category_uid':
        for opt in agg.get('options', []):
            category_map[opt['value']] = opt['label']

print(f"Found {len(category_map)} categories.")

# --------------------------
# Step 2: Scrape products for each category
# --------------------------
with open("products.txt", "w", encoding="utf-8") as f:
    for cat_uid, cat_label in category_map.items():
        print(f"\nScraping category: {cat_label} (UID: {cat_uid})")

        # fetch first page to get total_pages
        variables = {
            "pageSize": 20,
            "page": 1,
            "filter": {"category_uid": {"eq": cat_uid}},
            "sort": {}
        }
        resp = requests.post(url, json={"query": query_products, "variables": variables}, headers=headers)
        data = resp.json()["data"]["connection"]
        total_pages = data["pageInfo"]["totalPages"]

        for page in range(1, total_pages + 1):
            print(f"  Fetching page {page}/{total_pages}...")
            variables["page"] = page
            resp = requests.post(url, json={"query": query_products, "variables": variables}, headers=headers)
            products = resp.json()["data"]["connection"]["nodes"]

            for product in products:
                prod_id = product.get("id", "")
                name = product.get("name", "")
                price = product.get("price_range", {}).get("maximum_price", {}).get("final_price", {}).get("value", "")
                stock = product.get("stock_status", "")
                thumbnail = product.get("thumbnail", {}).get("url", "")
                
                # Map all product categories to names
                categories = []
                for cat in product.get("categories", []):
                    uid = cat.get("id") or cat.get("uid")
                    cat_name = category_map.get(uid, cat.get("name", "Unknown"))
                    categories.append(cat_name)
                
                f.write(f"{prod_id} | {name} | {price} | {stock} | {thumbnail} | {', '.join(categories)}\n")
              
            time.sleep(0.1)

print("\nAll products saved to products.txt!")
