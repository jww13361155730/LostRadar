import 'package:cached_network_image/cached_network_image.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/api_endpoints.dart';
import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../models/user.dart';
import '../../providers/auth_provider.dart';
import '../../widgets/app_snackbar.dart';

/// 编辑资料（docs/05 §4 #21）：昵称 / 邮箱 / 手机号 / 头像。
class ProfileEditPage extends StatefulWidget {
  const ProfileEditPage({super.key});

  @override
  State<ProfileEditPage> createState() => _ProfileEditPageState();
}

class _ProfileEditPageState extends State<ProfileEditPage> {
  static final RegExp _emailPattern = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  final TextEditingController _nicknameController = TextEditingController();
  final TextEditingController _emailController = TextEditingController();
  final TextEditingController _phoneController = TextEditingController();
  final ImagePicker _imagePicker = ImagePicker();

  bool _saving = false;
  bool _uploadingAvatar = false;

  @override
  void initState() {
    super.initState();
    final User? user = context.read<AuthProvider>().currentUser;
    _nicknameController.text = user?.nickname ?? '';
    _emailController.text = user?.email ?? '';
    _phoneController.text = user?.phone ?? '';
  }

  @override
  void dispose() {
    _nicknameController.dispose();
    _emailController.dispose();
    _phoneController.dispose();
    super.dispose();
  }

  Future<void> _pickAvatar() async {
    final XFile? picked = await _imagePicker.pickImage(source: ImageSource.gallery);
    if (picked == null || !mounted) {
      return;
    }
    final int size = await picked.length();
    if (!mounted) {
      return;
    }
    if (size > 5 * 1024 * 1024) {
      AppSnackbar.show(context, '头像不能超过 5MB');
      return;
    }
    setState(() => _uploadingAvatar = true);
    final AuthProvider auth = context.read<AuthProvider>();
    final bool ok = await auth.uploadAvatar(picked.path);
    if (!mounted) {
      return;
    }
    setState(() => _uploadingAvatar = false);
    AppSnackbar.show(context, ok ? '头像已更新' : (auth.error ?? '头像上传失败'));
  }

  Future<void> _save() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    setState(() => _saving = true);
    final AuthProvider auth = context.read<AuthProvider>();
    final String phone = _phoneController.text.trim();
    final bool ok = await auth.updateProfile(
      nickname: _nicknameController.text.trim(),
      email: _emailController.text.trim(),
      phone: phone.isEmpty ? null : phone,
    );
    if (!mounted) {
      return;
    }
    setState(() => _saving = false);
    if (!ok) {
      AppSnackbar.error(context, auth.error ?? '保存失败，请稍后重试');
      return;
    }
    AppSnackbar.success(context, '资料已保存');
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final User? user = context.watch<AuthProvider>().currentUser;

    return Scaffold(
      appBar: AppBar(title: const Text('编辑资料')),
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.all(AppSizes.pagePadding),
          children: <Widget>[
            Center(
              child: InkWell(
                onTap: _uploadingAvatar ? null : _pickAvatar,
                borderRadius: BorderRadius.circular(48),
                child: Stack(
                  alignment: Alignment.bottomRight,
                  children: <Widget>[
                    _avatar(user),
                    Container(
                      padding: const EdgeInsets.all(4),
                      decoration: const BoxDecoration(
                        color: AppColors.primary,
                        shape: BoxShape.circle,
                      ),
                      child: _uploadingAvatar
                          ? const SizedBox(
                              width: 12,
                              height: 12,
                              child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                            )
                          : const Icon(Icons.camera_alt_outlined, size: 12, color: Colors.white),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: AppSizes.spacing8),
            Center(
              child: Text('点击更换头像', style: Theme.of(context).textTheme.bodySmall),
            ),
            const SizedBox(height: AppSizes.spacing24),
            TextFormField(
              controller: _nicknameController,
              maxLength: 30,
              decoration: const InputDecoration(labelText: '昵称', counterText: ''),
              validator: (String? value) {
                if ((value ?? '').trim().isEmpty) {
                  return '昵称不能为空';
                }
                return null;
              },
            ),
            const SizedBox(height: AppSizes.spacing12),
            TextFormField(
              controller: _emailController,
              keyboardType: TextInputType.emailAddress,
              decoration: const InputDecoration(labelText: '邮箱'),
              validator: (String? value) {
                final String text = value?.trim() ?? '';
                if (text.isEmpty) {
                  return '邮箱不能为空';
                }
                if (!_emailPattern.hasMatch(text)) {
                  return '邮箱格式不正确';
                }
                return null;
              },
            ),
            const SizedBox(height: AppSizes.spacing12),
            TextFormField(
              controller: _phoneController,
              keyboardType: TextInputType.phone,
              maxLength: 20,
              decoration: const InputDecoration(labelText: '手机号（可选）', counterText: ''),
            ),
            const SizedBox(height: AppSizes.spacing16),
            Text(
              '用户名（${user?.username ?? ''}）不可修改；邮箱用于找回密码。',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSizes.spacing24),
          ],
        ),
      ),
      bottomNavigationBar: SafeArea(
        child: Container(
          padding: const EdgeInsets.all(AppSizes.pagePadding),
          decoration: const BoxDecoration(
            color: AppColors.surface,
            border: Border(top: BorderSide(color: AppColors.border, width: 0.5)),
          ),
          child: ElevatedButton(
            onPressed: _saving ? null : _save,
            child: _saving
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                  )
                : const Text('保存'),
          ),
        ),
      ),
    );
  }

  Widget _avatar(User? user) {
    final String url = ApiEndpoints.resolveMediaUrl(user?.avatarUrl);
    if (url.isEmpty) {
      return Container(
        width: 88,
        height: 88,
        decoration: const BoxDecoration(color: AppColors.primaryLight, shape: BoxShape.circle),
        child: const Icon(Icons.person, size: 44, color: AppColors.primary),
      );
    }
    return ClipOval(
      child: CachedNetworkImage(
        imageUrl: url,
        width: 88,
        height: 88,
        fit: BoxFit.cover,
        errorWidget: (BuildContext context, String _, Object _) => Container(
          width: 88,
          height: 88,
          color: AppColors.primaryLight,
          child: const Icon(Icons.person, size: 44, color: AppColors.primary),
        ),
      ),
    );
  }
}
