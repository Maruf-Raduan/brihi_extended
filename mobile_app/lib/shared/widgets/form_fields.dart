import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/utils/helpers.dart';

/// Decimal text field that also accepts Bangla digits; use `parseNum` to read it.
class NumberField extends StatelessWidget {
  const NumberField({
    super.key,
    required this.controller,
    required this.label,
    this.helper,
    this.hint,
    this.signed = false,
    this.integer = false,
    this.onChanged,
  });

  final TextEditingController controller;
  final String label;
  final String? helper;
  final String? hint;
  final bool signed;
  final bool integer;
  final ValueChanged<String>? onChanged;

  @override
  Widget build(BuildContext context) => TextField(
        controller: controller,
        onChanged: onChanged,
        keyboardType: TextInputType.numberWithOptions(decimal: !integer, signed: signed),
        inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'[0-9০-৯.,\-−]'))],
        decoration: InputDecoration(labelText: label, helperText: helper, helperMaxLines: 4, hintText: hint),
      );
}

/// Dropdown with a floating label.
class SelectField<T> extends StatelessWidget {
  const SelectField({
    super.key,
    required this.label,
    required this.value,
    required this.items,
    required this.onChanged,
    this.helper,
    this.hint,
  });

  final String label;
  final T? value;
  final List<DropdownMenuItem<T>> items;
  final ValueChanged<T?>? onChanged;
  final String? helper;
  final String? hint;

  @override
  Widget build(BuildContext context) => DropdownButtonFormField<T>(
        key: ValueKey(value),
        initialValue: value,
        items: items,
        onChanged: onChanged,
        isExpanded: true,
        hint: hint == null ? null : Text(hint!),
        decoration: InputDecoration(labelText: label, helperText: helper, helperMaxLines: 4),
      );
}

/// Read-only field that opens the date picker; the value is an ISO date (`YYYY-MM-DD`) or empty.
class DateField extends StatelessWidget {
  const DateField({super.key, required this.label, required this.value, required this.onChanged, this.clearable = false});

  final String label;
  final String value;
  final ValueChanged<String> onChanged;
  final bool clearable;

  Future<void> _pick(BuildContext context) async {
    final initial = DateTime.tryParse(value) ?? DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: DateTime(2000),
      lastDate: DateTime(2100),
      locale: context.i18nRead.locale,
    );
    if (picked != null) onChanged(dateToIso(picked));
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return InkWell(
      borderRadius: BorderRadius.circular(12),
      onTap: () => _pick(context),
      child: InputDecorator(
        decoration: InputDecoration(
          labelText: label,
          suffixIcon: clearable && value.isNotEmpty
              ? IconButton(icon: const Icon(Icons.clear), onPressed: () => onChanged(''))
              : const Icon(Icons.calendar_today_outlined, size: 20),
        ),
        child: Text(value.isEmpty ? ' ' : i18n.d(value)),
      ),
    );
  }
}

/// Vertical list of form children with even spacing.
class FormColumn extends StatelessWidget {
  const FormColumn({super.key, required this.children, this.spacing = 14});

  final List<Widget> children;
  final double spacing;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var i = 0; i < children.length; i++) ...[
            if (i > 0) SizedBox(height: spacing),
            children[i],
          ],
        ],
      );
}
