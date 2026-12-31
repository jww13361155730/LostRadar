import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_sizes.dart';
import '../../core/routes/app_routes.dart';
import '../../providers/auth_provider.dart';
import '../../widgets/app_snackbar.dart';

/// 修改密码页（docs/05 §4 附属页面）。
///
/// `forced == true` 时为"初始密码强制修改"：不显示返回按钮，也不能通过手势返回。
class ChangePasswordPage extends StatefulWidget {
  const ChangePasswordPage({super.key, this.forced = false});

  final bool forced;

  @override
  State<ChangePasswordPage> createState() => _ChangePasswordPageState();
}

class _ChangePasswordPageState extends State<ChangePasswordPage> {
  static final RegExp _passwordPattern = RegExp(r'^(?=.*[A-Za-z])(?=.*\d).{6,}$');

  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  final TextEditingController _oldController = TextEditingController();
  final TextEditingController _newController = TextEditingController();
  final TextEditingController _confirmController = TextEditingController();
  bool _submitting = false;

  @override
  void dispose() {
    _oldController.dispose();
    _newController.dispose();
    _confirmController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    setState(() => _submitting = true);
    final AuthProvider auth = context.read<AuthProvider>();
    final bool ok = await auth.changePassword(
      oldPassword: _oldController.text,
      newPassword: _newController.text,
    );
    if (!mounted) {
      return;
    }
    setState(() => _submitting = false);

    if (!ok) {
      AppSnackbar.error(context, auth.error ?? '修改密码失败，请稍后重试');
      return;
    }
    AppSnackbar.success(context, '密码修改成功');
    if (widget.forced) {
      Navigator.of(context).pushNamedAndRemoveUntil(AppRoutes.main, (Route<dynamic> route) => false);
    } else {
      Navigator.of(context).pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final Widget body = SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(AppSizes.pagePadding),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: <Widget>[
              const SizedBox(height: AppSizes.spacing8),
              if (widget.forced) ...<Widget>[
                Text(
                  '首次登录需要修改初始密码后才能继续使用',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                const SizedBox(height: AppSizes.spacing16),
              ],
              TextFormField(
                controller: _oldController,
                obscureText: true,
                textInputAction: TextInputAction.next,
                decoration: const InputDecoration(
                  labelText: '当前密码',
                  prefixIcon: Icon(Icons.lock_outline),
                ),
                validator: (String? value) {
                  if (value == null || value.isEmpty) {
                    return '请输入当前密码';
                  }
                  return null;
                },
              ),
              const SizedBox(height: AppSizes.spacing12),
              TextFormField(
                controller: _newController,
                obscureText: true,
                textInputAction: TextInputAction.next,
                decoration: const InputDecoration(
                  labelText: '新密码',
                  helperText: '至少 6 位，需同时包含字母和数字',
                  prefixIcon: Icon(Icons.lock_reset_outlined),
                ),
                validator: (String? value) {
                  final String text = value ?? '';
                  if (text.isEmpty) {
                    return '请输入新密码';
                  }
                  if (!_passwordPattern.hasMatch(text)) {
                    return '密码至少 6 位，且需同时包含字母和数字';
                  }
                  if (text == _oldController.text) {
                    return '新密码不能与当前密码相同';
                  }
                  return null;
                },
              ),
              const SizedBox(height: AppSizes.spacing12),
              TextFormField(
                controller: _confirmController,
                obscureText: true,
                textInputAction: TextInputAction.done,
                onFieldSubmitted: (_) => _submit(),
                decoration: const InputDecoration(
                  labelText: '确认新密码',
                  prefixIcon: Icon(Icons.check_circle_outline),
                ),
                validator: (String? value) {
                  if (value != _newController.text) {
                    return '两次输入的新密码不一致';
                  }
                  return null;
                },
              ),
              const SizedBox(height: AppSizes.spacing24),
              ElevatedButton(
                onPressed: _submitting ? null : _submit,
                child: _submitting
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                      )
                    : const Text('确认修改'),
              ),
            ],
          ),
        ),
      ),
    );

    return PopScope(
      canPop: !widget.forced,
      child: Scaffold(
        appBar: AppBar(
          title: Text(widget.forced ? '修改初始密码' : '修改密码'),
          automaticallyImplyLeading: !widget.forced,
        ),
        body: body,
      ),
    );
  }
}
