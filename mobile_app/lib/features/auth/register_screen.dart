import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/auth/auth_scaffold.dart';
import 'package:brihi/shared/widgets/brand.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/notice.dart';

final _phonePattern = RegExp(r'^\+?[0-9]{7,15}$');
const _minPasswordLength = 8;

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _name = TextEditingController();
  final _phone = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _obscure = true;
  String? _error;
  String? _phoneError;
  String? _passwordError;

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    _password.dispose();
    super.dispose();
  }

  bool get _canSubmit => _name.text.trim().isNotEmpty && _phone.text.trim().isNotEmpty && _password.text.isNotEmpty;

  Future<void> _submit() async {
    final i18n = context.i18nRead;
    final auth = context.read<AuthController>();
    final phone = toLatinDigits(_phone.text.trim());
    setState(() {
      _phoneError = _phonePattern.hasMatch(phone) ? null : i18n.t('auth.phone.hint');
      _passwordError = _password.text.length >= _minPasswordLength ? null : i18n.t('auth.password.hint');
      _error = null;
    });
    if (_phoneError != null || _passwordError != null) return;

    setState(() => _busy = true);
    try {
      await auth.register(
        phone: phone,
        fullName: _name.text.trim(),
        password: _password.text,
        language: i18n.lang,
      );
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e is ApiException && e.status == 409
            ? i18n.t('auth.phoneTaken')
            : errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong'));
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return AuthScaffold(
      title: i18n.t('auth.registerTitle'),
      subtitle: i18n.t('auth.registerSub'),
      children: [
        TextField(
          controller: _name,
          textCapitalization: TextCapitalization.words,
          autofillHints: const [AutofillHints.name],
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(labelText: i18n.t('auth.fullName')),
        ),
        const SizedBox(height: 14),
        TextField(
          controller: _phone,
          keyboardType: TextInputType.phone,
          autofillHints: const [AutofillHints.username],
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(
            labelText: i18n.t('auth.phone'),
            helperText: i18n.t('auth.phone.hint'),
            errorText: _phoneError,
          ),
        ),
        const SizedBox(height: 14),
        TextField(
          controller: _password,
          obscureText: _obscure,
          autofillHints: const [AutofillHints.newPassword],
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(
            labelText: i18n.t('auth.password'),
            helperText: i18n.t('auth.password.hint'),
            errorText: _passwordError,
            suffixIcon: IconButton(
              icon: Icon(_obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined),
              onPressed: () => setState(() => _obscure = !_obscure),
            ),
          ),
        ),
        const SizedBox(height: 14),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(i18n.t('auth.language'), style: const TextStyle(fontWeight: FontWeight.w700)),
                const LangToggle(),
              ],
            ),
          ),
        ),
        if (_error != null) ...[
          const SizedBox(height: 14),
          Notice(tone: NoticeTone.error, message: _error),
        ],
        const SizedBox(height: 18),
        BusyButton(label: i18n.t('auth.register'), busy: _busy, expand: true, onPressed: _canSubmit ? _submit : null),
        const SizedBox(height: 8),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(i18n.t('auth.haveAccount')),
            TextButton(onPressed: () => context.go('/login'), child: Text(i18n.t('auth.login'))),
          ],
        ),
      ],
    );
  }
}
