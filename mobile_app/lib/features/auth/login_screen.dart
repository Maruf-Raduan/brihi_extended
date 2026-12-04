import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/config/env.dart';
import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/auth/auth_scaffold.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/notice.dart';

/// Demo farmer created by `agri-db seed --demo`; only offered when built with `SHOW_DEMO_LOGIN=true`.
const _demoPhone = '+8801700000000';
const _demoPassword = 'demo-pass-123';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _phone = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _obscure = true;
  String? _error;

  @override
  void dispose() {
    _phone.dispose();
    _password.dispose();
    super.dispose();
  }

  bool get _canSubmit => _phone.text.trim().isNotEmpty && _password.text.isNotEmpty;

  Future<void> _submit() async {
    final i18n = context.i18nRead;
    final auth = context.read<AuthController>();
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await auth.login(toLatinDigits(_phone.text.trim()), _password.text);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e is ApiException && e.status == 401
            ? i18n.t('auth.wrongLogin')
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
      title: i18n.t('auth.loginTitle'),
      subtitle: i18n.t('auth.loginSub'),
      children: [
        TextField(
          controller: _phone,
          keyboardType: TextInputType.phone,
          autofillHints: const [AutofillHints.username],
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(labelText: i18n.t('auth.phone'), helperText: i18n.t('auth.phone.hint')),
        ),
        const SizedBox(height: 14),
        TextField(
          controller: _password,
          obscureText: _obscure,
          autofillHints: const [AutofillHints.password],
          onChanged: (_) => setState(() {}),
          onSubmitted: (_) => _canSubmit && !_busy ? _submit() : null,
          decoration: InputDecoration(
            labelText: i18n.t('auth.password'),
            suffixIcon: IconButton(
              icon: Icon(_obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined),
              onPressed: () => setState(() => _obscure = !_obscure),
            ),
          ),
        ),
        if (_error != null) ...[
          const SizedBox(height: 14),
          Notice(tone: NoticeTone.error, message: _error),
        ],
        const SizedBox(height: 18),
        BusyButton(label: i18n.t('auth.login'), busy: _busy, expand: true, onPressed: _canSubmit ? _submit : null),
        if (Env.showDemoLogin)
          TextButton(
            onPressed: () => setState(() {
              _phone.text = _demoPhone;
              _password.text = _demoPassword;
            }),
            child: Text(i18n.t('auth.demo')),
          ),
        const SizedBox(height: 8),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(i18n.t('auth.noAccount')),
            TextButton(onPressed: () => context.go('/register'), child: Text(i18n.t('auth.register'))),
          ],
        ),
      ],
    );
  }
}
