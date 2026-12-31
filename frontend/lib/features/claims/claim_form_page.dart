import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/app_colors.dart';
import '../../core/constants/app_sizes.dart';
import '../../core/network/api_exception.dart';
import '../../core/routes/app_routes.dart';
import '../../providers/auth_provider.dart';
import '../../services/claim_service.dart';
import '../../widgets/app_snackbar.dart';

/// 提交认领申请（docs/05 §4 #11）。
///
/// 字段规则与后端一致：说明 20~500 字，特征验证 10~500 字。
class ClaimFormPage extends StatefulWidget {
  const ClaimFormPage({super.key, required this.itemId, required this.itemTitle});

  final int itemId;
  final String itemTitle;

  @override
  State<ClaimFormPage> createState() => _ClaimFormPageState();
}

class _ClaimFormPageState extends State<ClaimFormPage> {
  final ClaimService _service = ClaimService();
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  final TextEditingController _messageController = TextEditingController();
  final TextEditingController _verificationController = TextEditingController();
  bool _submitting = false;

  @override
  void dispose() {
    _messageController.dispose();
    _verificationController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    if (!context.read<AuthProvider>().isLoggedIn) {
      AppSnackbar.show(context, '请先登录');
      Navigator.of(context).pushNamed(AppRoutes.login);
      return;
    }

    setState(() => _submitting = true);
    try {
      await _service.submit(
        widget.itemId,
        message: _messageController.text.trim(),
        verificationInfo: _verificationController.text.trim(),
      );
      if (!mounted) {
        return;
      }
      AppSnackbar.success(context, '认领申请已提交，等待发布者处理');
      Navigator.of(context).pop(true);
    } on ApiException catch (exception) {
      if (mounted) {
        AppSnackbar.error(context, exception.friendlyMessage);
      }
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('申请认领')),
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.all(AppSizes.pagePadding),
          children: <Widget>[
            Container(
              padding: const EdgeInsets.all(AppSizes.cardPadding),
              decoration: BoxDecoration(
                color: AppColors.primaryLight,
                borderRadius: BorderRadius.circular(AppSizes.radiusCard),
              ),
              child: Row(
                children: <Widget>[
                  const Icon(Icons.info_outline, size: 18, color: AppColors.primary),
                  const SizedBox(width: AppSizes.spacing8),
                  Expanded(
                    child: Text(
                      '你正在申请认领「${widget.itemTitle}」，请如实描述以便发布者确认。',
                      style: const TextStyle(
                        fontSize: AppSizes.bodyFontSize,
                        color: AppColors.primary,
                      ),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSizes.spacing16),
            TextFormField(
              controller: _messageController,
              maxLines: 4,
              maxLength: 500,
              // 输入即校验：错误提示会随内容达标自动消失，不会一直残留红字
              autovalidateMode: AutovalidateMode.onUserInteraction,
              decoration: const InputDecoration(
                labelText: '认领说明（双方可见）',
                alignLabelWithHint: true,
                hintText: '说明你与该物品的关系、丢失时间地点等',
              ),
              validator: (String? value) {
                final String text = value?.trim() ?? '';
                if (text.length < 20) {
                  return '认领说明至少 20 个字';
                }
                return null;
              },
            ),
            const SizedBox(height: AppSizes.spacing12),
            TextFormField(
              controller: _verificationController,
              maxLines: 4,
              maxLength: 500,
              autovalidateMode: AutovalidateMode.onUserInteraction,
              decoration: const InputDecoration(
                labelText: '特征验证信息',
                alignLabelWithHint: true,
                hintText: '只有你与发布者可见，例如划痕、贴纸、内含物品等',
              ),
              validator: (String? value) {
                final String text = value?.trim() ?? '';
                if (text.length < 10) {
                  return '特征验证信息至少 10 个字';
                }
                return null;
              },
            ),
            const SizedBox(height: AppSizes.spacing16),
            Text(
              '提交后请等待发布者处理；同一物品只能有一条进行中的申请。',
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
            onPressed: _submitting ? null : _submit,
            child: _submitting
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                  )
                : const Text('提交申请'),
          ),
        ),
      ),
    );
  }
}
