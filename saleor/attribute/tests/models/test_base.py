from saleor.attribute import AttributeEntityType, AttributeInputType, AttributeType
from saleor.attribute.models import Attribute, AttributeValue


def test_attribute_value_setting_up_max_sort_order():
    # given
    attribute = Attribute.objects.create(
        slug="test-slug",
        name="test name",
        type=AttributeType.PRODUCT_TYPE,
    )
    assert attribute.max_sort_order is None

    # when
    attribute_value = AttributeValue.objects.create(
        attribute=attribute, name="value", slug="value"
    )

    # then
    assert attribute_value.sort_order == 0
    assert attribute.max_sort_order == 0


def test_attribute_value_using_max_sort_order_from_parent():
    # given
    attribute = Attribute.objects.create(
        slug="test-slug",
        name="test name",
        type=AttributeType.PRODUCT_TYPE,
        max_sort_order=1337,
    )
    assert attribute.max_sort_order == 1337

    # when
    attribute_value = AttributeValue.objects.create(
        attribute=attribute, name="value", slug="value"
    )

    # then
    assert attribute_value.sort_order == 1338
    assert attribute.max_sort_order == 1338


def test_attribute_value_sort_order_when_attribute_has_other_values():
    # given
    attribute = Attribute.objects.create(
        slug="test-slug",
        name="test name",
        type=AttributeType.PRODUCT_TYPE,
    )
    AttributeValue.objects.create(
        attribute=attribute, name="value", slug="value", sort_order=1
    )
    assert attribute.max_sort_order == 0

    # when
    attribute_value = AttributeValue.objects.create(
        attribute=attribute, name="value2", slug="value2"
    )

    # then
    assert attribute_value.sort_order == 1
    assert attribute.max_sort_order == 1


def test_max_sort_order_when_deleting_attribute_value():
    # given
    attribute = Attribute.objects.create(
        slug="test-slug",
        name="test name",
        type=AttributeType.PRODUCT_TYPE,
    )
    value = AttributeValue.objects.create(
        attribute=attribute, name="value", slug="value", sort_order=1
    )
    value2 = AttributeValue.objects.create(
        attribute=attribute, name="value2", slug="value2", sort_order=2
    )
    assert attribute.max_sort_order == 1

    # when
    value.delete()

    # then
    attribute.refresh_from_db()
    assert attribute.max_sort_order == 0
    value2.refresh_from_db()
    assert value2.sort_order == 0


def test_max_sort_order_none_when_deleting_attribute_value_with_sort_order_0():
    # given
    attribute = Attribute.objects.create(
        slug="test-slug",
        name="test name",
        type=AttributeType.PRODUCT_TYPE,
    )
    value = AttributeValue.objects.create(
        attribute=attribute, name="value", slug="value", sort_order=1
    )
    value2 = AttributeValue.objects.create(
        attribute=attribute, name="value2", slug="value2"
    )

    attribute.max_sort_order = None
    attribute.save()
    assert attribute.max_sort_order is None
    assert value.sort_order == 0
    assert value2.sort_order == 1

    # when
    value.delete()

    # then
    attribute.refresh_from_db()
    assert attribute.max_sort_order == 0
    value2.refresh_from_db()
    assert value2.sort_order == 0


def test_max_sort_order_0_when_deleting_attribute_value_with_sort_order_0():
    # given
    attribute = Attribute.objects.create(
        slug="test-slug",
        name="test name",
        type=AttributeType.PRODUCT_TYPE,
    )
    value = AttributeValue.objects.create(
        attribute=attribute, name="value", slug="value"
    )
    value2 = AttributeValue.objects.create(
        attribute=attribute, name="value2", slug="value2"
    )

    attribute.max_sort_order = 0
    attribute.save()
    assert attribute.max_sort_order == 0
    assert value.sort_order == 0
    assert value2.sort_order == 1

    # when
    value.delete()

    # then
    attribute.refresh_from_db()
    assert attribute.max_sort_order == 0
    value2.refresh_from_db()
    assert value2.sort_order == 0


def test_bulk_update_or_create_locks_rows_before_update(assert_locks_rows_before_write):
    # given
    attribute = Attribute.objects.create(
        slug="test-slug",
        name="test name",
        type=AttributeType.PRODUCT_TYPE,
    )
    value = AttributeValue.objects.create(
        attribute=attribute, name="value", slug="value"
    )
    new_name = "updated name"

    # when
    with assert_locks_rows_before_write():
        results = AttributeValue.objects.bulk_update_or_create(
            [
                {
                    "attribute": attribute,
                    "slug": value.slug,
                    "defaults": {"name": new_name},
                }
            ]
        )

    # then
    value.refresh_from_db(fields=("name",))
    assert value.name == new_name
    assert results == [value]


def test_bulk_get_or_create_matches_existing_values_with_one_query(
    product_list, django_assert_num_queries
):
    # given
    attribute = Attribute.objects.create(
        slug="related-products",
        name="Related products",
        type=AttributeType.PRODUCT_TYPE,
        input_type=AttributeInputType.REFERENCE,
        entity_type=AttributeEntityType.PRODUCT,
    )
    existing_values = AttributeValue.objects.bulk_create(
        [
            AttributeValue(
                attribute=attribute,
                name=product.name,
                slug=f"value-{product.pk}",
                reference_product=product,
            )
            for product in product_list
        ]
    )
    # input order differs from database order; one value does not exist yet
    objects_data = [
        {
            "attribute": attribute,
            "slug": f"value-{product.pk}",
            "defaults": {"name": product.name},
            "reference_product": product,
        }
        for product in reversed(product_list)
    ]
    objects_data.append(
        {
            "attribute": attribute,
            "slug": "new-value",
            "defaults": {"name": "New value"},
            "reference_product": product_list[0],
        }
    )

    # when
    with django_assert_num_queries(2):  # select existing values, create new one
        results = AttributeValue.objects.bulk_get_or_create(objects_data)

    # then
    assert results[:-1] == list(reversed(existing_values))
    assert results[-1].slug == "new-value"
    assert (
        AttributeValue.objects.filter(attribute=attribute).count()
        == len(product_list) + 1
    )
